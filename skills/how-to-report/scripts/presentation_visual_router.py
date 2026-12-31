"""Abstract-to-Visual Topology, Chart & Variant Routing Engine for HTR.

Solves two chronic failure modes of automated presentation generation:
1. "Template Rotation": lazily rotating the same 3-4 blocks regardless of the slide's
   true logical relationship.
2. "Silent Simplification": truncating a real 6x5 swimlane or 8-step workflow down to 3x3
   instead of invoking elastic variants, structural orientation shifts, or `ui.custom_svg`.

Entry point: `route_visual(intent, data_shape="", used_blocks=None, top_k=4)`
CLI: `report_engine.py route --intent "..." [--data-shape ...] [--used "a,b"]`
"""
from __future__ import annotations

import copy
import re

from presentation_icons import SEMANTIC_ICONS
from presentation_ui_blocks import BLOCK_SEMANTICS, UI_BLOCKS


# Curated decision rules covering ALL 34 topologies/custom_svg AND high-value FT 68 charts.
# Each rule encodes: id, kind (ui_block | ft_chart), family, keywords (weighted), data_shapes,
# capacity/variants guidance, visual_encoding, anti_pattern, and optional ft_asset.
ROUTING_RULES: list[dict] = [
    # --- 1. Bespoke physical / spatial / hybrid -> ui.custom_svg ---
    {
        "target": "ui.custom_svg", "kind": "ui_block", "family": "bespoke_spatial",
        "label": "手画原生可编辑 SVG（支持 <icon/> 矢量图标宏）",
        "keywords": {
            "物理": 6, "旁路": 6, "硬件": 5, "产线": 5, "机房": 5, "车间": 5, "平面": 5, "示意图": 5,
            "定制": 5, "隐喻": 5, "手画": 7, "自定义svg": 8, "custom_svg": 8, "原理图": 6, "接线": 6,
            "plc": 5, "网关": 4, "镜像": 4, "设备拓扑": 6, "空间布局": 6, "园区": 4, "现场拓扑": 6,
        },
        "data_shapes": ("spatial_custom", "physical", "bespoke"),
        "variants": "不限行列形状，直写 viewBox 坐标系 + <icon name='...'/> 嵌入 74 枚语义矢量图标，自动按槽位缩放并校验 ≥9pt 导出原生可编辑 PPT 形状组。",
        "visual_encoding": "用空间位置、连线走向、虚实隔离框与真实语义图标直接还原物理/业务现场，消灭纯文字说明。",
        "anti_pattern": "标准泳道/甘特/漏斗/瀑布/时序图可直接用参数化积木，不必手写 SVG 重复造轮子。",
    },
    # --- 2. Process, Step, Swimlane, Sequence, Value Chain ---
    {
        "target": "ui.swimlane_flow", "kind": "ui_block", "family": "process_interaction",
        "label": "弹性跨部门泳道图（2–8 阶段 × 2–7 泳道）",
        "keywords": {
            "泳道": 9, "跨部门": 7, "交接": 6, "权责": 5, "流转": 5, "协同": 2, "分工": 5,
            "谁在什么时候": 7, "部门": 1.5, "角色": 1.5, "复核": 1.5, "审批流": 6, "工单": 4,
            "多阶段": 2, "行列": 5, "swimlane": 9, "非正式网络": 6, "制度空转": 6, "跨层级": 7, "基层执行": 6, "三层联动": 6,
        },
        "data_shapes": ("swimlane", "cross_functional", "flow"),
        "variants": "弹性支持 2–8 阶段 × 2–7 泳道（最多 42 节点，6 列 5 行直接画，严禁阉割成 3×3）；少泳道多阶段（如 3 部门 × 7 阶段）设 orientation='vertical' 转为纵泳道；支持 lanes[].icon / nodes[].icon 或 auto_icons=true。",
        "visual_encoding": "纵轴固定责任主体、横轴推进流程阶段、跨泳道折线箭头暴露往返断点与瓶颈部门。",
        "anti_pattern": "单部门纯线性步骤改用 ui.step_sequence；强调系统间精确调用与异步回调改用 ui.sequence_diagram。",
    },
    {
        "target": "ui.sequence_diagram", "kind": "ui_block", "family": "process_interaction",
        "label": "弹性 UML 时序图（2–7 生命线 × 2–14 消息）",
        "keywords": {
            "时序": 9, "接口": 6, "调用": 6, "回调": 6, "异步": 5, "同步": 4, "报文": 5,
            "系统交互": 7, "协议": 5, "请求": 4, "响应": 4, "生命线": 8, "uml": 8, "sequence": 9,
            "推送": 4, "校验返回": 5, "微服务": 5, "鉴权": 5,
            "审批流转时序": 8, "系统对接": 7, "数据回传": 7, "接口调用": 8, "消息交互": 8,
        },
        "data_shapes": ("sequence", "interaction"),
        "variants": "弹性支持 2–7 个参与者生命线 × 2–14 条编号消息（sync 实线 / return 虚线 / self 自环），支持 phases 背景阶段带与 participants[].icon。",
        "visual_encoding": "顶部横向排列系统/角色生命线，纵轴自上而下严格编码交互先后次序与阻塞回传。",
        "anti_pattern": "非严格消息交互的跨部门业务流改用 ui.swimlane_flow。",
    },
    {
        "target": "ui.step_sequence", "kind": "ui_block", "family": "process_interaction",
        "label": "弹性步序图（2–10 步 · 单行 / S 形双行）",
        "keywords": {
            "步序": 9, "步骤": 7, "操作手册": 6, "实施步骤": 7, "分步": 6, "落地动作": 5,
            "按序": 5, "四步": 6, "五步": 6, "六步": 6, "八步": 7, "动作清单": 5, "sop": 6, "playbook": 6,
        },
        "data_shapes": ("steps", "sequence_linear"),
        "variants": "弹性支持 2–10 步：2–5 步单行展开，6–10 步自动（或 variant='serpentine'）切为 S 形双行带折返箭头；每卡支持 icon、items 交付物与 owner/gate 底条。",
        "visual_encoding": "01–10 编号徽章 + 顺次箭头 + 底部责任闸门条，强化执行节奏与卡点高亮。",
        "anti_pattern": "含条件分支回环用 ui.process_flow；跨部门交接用 ui.swimlane_flow；强调价值链增值用 ui.chevron_flow；纯数值摊算/费用加减桥（如 1700→-907→793）严禁用步序图，改用 ui.budget_bridge 或 ui.kpi_strip + ui.evidence_table。",
    },
    {
        "target": "ui.process_flow", "kind": "ui_block", "family": "process_interaction",
        "label": "条件流程图（含分支/回环，最多 8 列）",
        "keywords": {
            "流程图": 8, "判断": 5, "分支": 5, "回环": 6, "退回": 5, "驳回": 6, "异常处理": 5,
            "菱形": 6, "闭环流程": 5, "条件流转": 7, "process": 6,
            "排队": 8, "瓶颈": 7, "利用率": 7, "toc": 8, "阻塞环节": 7, "在制品": 7, "松耦合": 6,
        },
        "data_shapes": ("flow", "branching"),
        "variants": "支持 2–16 节点、1–28 连线、主干(lane 0) + 异常分支(lane 1)、最多 8 列，菱形判断节点与回环总线自动避让。",
        "visual_encoding": "菱形条件节点显式区分正常主路径与异常退回分支。",
        "anti_pattern": "无条件分支的线性步骤改用 ui.step_sequence；纯多级是非决策闸门改用 ui.decision_tree。",
    },
    {
        "target": "ui.chevron_flow", "kind": "ui_block", "family": "process_interaction",
        "label": "价值链大箭头图（2–8 阶段 · 自动单/双行）",
        "keywords": {
            "阶段递进": 7, "大箭头": 7, "端到端": 6, "全链路": 6, "演进阶段": 6, "生命周期": 6,
            "客户旅程": 6, "价值流": 6, "chevron": 8,
        },
        "data_shapes": ("stages", "value_stream"),
        "variants": "弹性支持 2–8 阶段（7–8 阶段自动拆双行避免窄挤），顶部咬合箭头支持 icon，下挂交付项与阶段 KPI 底条。",
        "visual_encoding": "咬合大箭头天然传达“不可跳过、逐段推进”的端到端演进感。",
        "anti_pattern": "需要明确展示上方支撑活动（HR/IT/采购）与下方主活动的企业价值链时，升级为 ui.porter_value_chain。",
    },
    {
        "target": "ui.porter_value_chain", "kind": "ui_block", "family": "process_interaction",
        "label": "波特价值链（1–5 支撑活动 + 3–7 基本活动 + 利润箭头）",
        "keywords": {
            "波特": 9, "价值链": 8, "支撑活动": 7, "基本活动": 7, "利润率": 5, "价值创造": 6,
            "研发生产销售": 6, "供应链价值": 5, "porter": 9,
        },
        "data_shapes": ("value_chain",),
        "variants": "弹性支持 1–5 条横向支撑活动 + 3–7 个咬合主活动列 + 右侧贯通价值/利润大箭头（outcome）。",
        "visual_encoding": "上方支撑活动横贯全链、下方主活动递进增值、右侧汇聚产出利润，直指价值瓶颈环节。",
        "anti_pattern": "无上下支撑/基本之分的简单阶段流改用 ui.chevron_flow。",
    },
    # --- 3. Schedule & Roadmap ---
    {
        "target": "ui.gantt_roadmap", "kind": "ui_block", "family": "schedule_plan",
        "label": "进阶甘特路线图（2–18 任务 · 基线延期红段 + 依赖 + 今日线）",
        "keywords": {
            "甘特": 9, "排期": 7, "延期": 7, "基线": 7, "关键路径": 7, "工期": 6, "依赖": 5,
            "进度计划": 7, "里程碑": 5, "滞后": 5, "双层日历": 6, "gantt": 9,
            "cpm": 8, "浮动时间": 7, "赶工": 7, "多路径汇聚": 7,
        },
        "data_shapes": ("time_schedule", "gantt"),
        "variants": "弹性支持 2–18 条任务（自动压缩行高保证 ≥9pt）、任务分组、进度填充、baseline_end 延期红段、status_date 今日线与前后置依赖折线。",
        "visual_encoding": "条长直接编码持续天数，红段精确暴露相对基线延误的净天数与受牵连下游里程碑。",
        "anti_pattern": "仅有 2–5 个单点死线无跨度改用 ui.interval_timeline；按季度跨列规划多条线改用 ui.workstream_roadmap。",
    },
    {
        "target": "ui.workstream_roadmap", "kind": "ui_block", "family": "schedule_plan",
        "label": "工作流季度/阶段路线图（2–8 条线 × 2–8 周期）",
        "keywords": {
            "路线图": 8, "季度": 6, "工作流": 6, "条线": 6, "中长期": 6, "年度规划": 6,
            "阶段闸门": 6, "并行推进": 5, "roadmap": 8, "q1": 5, "q2": 5,
            "年度节奏": 8, "推进计划": 7, "分季度": 8, "多线并行": 8, "全年排期": 7, "三阶段推进": 7,
        },
        "data_shapes": ("roadmap", "workstream"),
        "variants": "弹性支持 2–8 个周期列（季度/月份/版本）× 2–8 条工作流，支持 current_period 当前期高亮带与底部阶段闸门。",
        "visual_encoding": "条线横向并列 + 周期纵向对齐，清晰呈现多团队跨季协同节奏与统一验收闸门。",
        "anti_pattern": "需要精确到具体日期和延期天数时改用 ui.gantt_roadmap。",
    },
    {
        "target": "ui.interval_timeline", "kind": "ui_block", "family": "schedule_plan",
        "label": "时间轴（支持真实天数比例拉距与 spacing='equal' 历年等距模式 · 横/纵自适应）",
        "keywords": {
            "时间轴": 8, "时间线": 9, "历年": 9, "发展历程": 9, "历史沿革": 9, "历史回顾": 8,
            "大事记": 8, "年度回顾": 8, "演进历程": 8, "当前时间节点": 8, "时间节点": 7,
            "时间点": 6, "下一步": 6, "截止": 6, "死线": 6, "未来两周": 6,
            "节点安排": 6, "里程碑节点": 5, "timeline": 8, "时点": 5,
        },
        "data_shapes": ("timeline", "milestones", "chronology"),
        "variants": "支持按真实 date/offset 比例拉距，或设 spacing='equal'（/仅传 label）作等距历年时间线；在右辅窄栏（≤560px）自动切换为竖向紧凑时间轴（orientation='auto'|'horizontal'|'vertical'）。",
        "visual_encoding": "比例模式以间距编码紧迫度；等距模式以清晰横轴呈现历年演进与当前节点定位。",
        "anti_pattern": "任务有持续周期和并行重叠时改用 ui.gantt_roadmap。",
    },
    # --- 4. Structure, Hierarchy, Layers, Mind Map ---
    {
        "target": "ui.house_pillars", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "弹性战略屋（L3 重建筑轨：屋顶 + 2–6 承重支柱 + 地基 + 侧栏）",
        "ontological_level": "L3_architectural",
        "ink_weight": "heavy",
        "keywords": {
            "战略屋": 9, "房型图": 9, "支柱": 7, "顶层目标": 7, "底座": 2.5, "地基": 6,
            "三大抓手": 6, "体系框架": 3, "治理体系": 2.5, "战略规划": 3.5, "house": 8,
        },
        "data_shapes": ("strategy_house", "pillars"),
        "variants": "弹性支持 2–6 根支柱、可选横梁 beam、右侧跨层治理栏 side_rail 及支柱语义图标（标准高管简洁风格）。",
        "visual_encoding": "屋顶定北极星、支柱立核心战场（仅亮 1 根主攻柱）、地基锁共享底座。",
        "anti_pattern": "仅限真实三层承重战略/产品架构蓝图；严禁用于常规运维职责清单/明细/范围列表（过重且伪造承重隐喻，降级 ui.evidence_table / ui.card_grid / 无屋顶 ui.business_capability_map）；纯技术分层改 ui.architecture_frame。",
    },
    {
        "target": "ui.architecture_frame", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "弹性分层架构框架图（2–7 层 + 左右贯穿竖栏）",
        "keywords": {
            "架构": 8, "分层": 8, "框架图": 8, "技术栈": 7, "系统架构": 8, "中台": 5,
            "数据层": 6, "应用层": 6, "接入层": 6, "安全合规": 4, "architecture": 8,
        },
        "data_shapes": ("layers", "architecture"),
        "variants": "弹性支持 2–7 层、层内子域分组 groups、左右贯穿竖栏 left_rail/right_rail、层间流向箭头与层头语义图标。",
        "visual_encoding": "自上而下分层解耦 + 左右贯穿安全/运维保障，单层标蓝精准定位本期改造切入面。",
        "anti_pattern": "涉及具体物理设备/产线旁路接线示意时，升级为 ui.custom_svg。",
    },
    {
        "target": "ui.business_capability_map", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "无屋顶业务能力地图（2–5 能力域 × 子能力卡 + 共享支撑带）",
        "keywords": {
            "能力地图": 11, "业务能力": 10, "能力域": 9, "能力盘点": 9, "能力版图": 9, "能力矩阵": 8,
            "成熟度盘点": 8, "无屋顶架构": 10, "business_capability_map": 11, "capability map": 11,
            "capability": 7, "功能版图": 8, "模块盘点": 7,
        },
        "data_shapes": ("capability_map", "domains", "grouping"),
        "variants": "支持 2–5 个无屋顶能力域（columns 竖列或 rows 横排）× 每域 1–6 张子能力卡（状态胶囊与焦点高亮）+ 可选底部 shared_enablers 共享支撑带。",
        "visual_encoding": "平顶域容器清晰隔离业务能力版图与成熟度瓶颈，杜绝无真实屋顶/地基时强套房型图 house_pillars。",
        "anti_pattern": "纯 IT 技术分层用 ui.architecture_frame；具备真实顶层因果目标+共享地基时才用 ui.house_pillars。",
    },
    {
        "target": "ui.state_transition", "kind": "ui_block", "family": "process_interaction",
        "label": "有限状态转换图（3–8 状态节点 · 初始/风险/终态 + 触发/守卫边与回退）",
        "keywords": {
            "状态图": 11, "状态机": 11, "状态转换": 11, "状态流转": 10, "生命周期状态": 10,
            "state machine": 11, "state transition": 11, "state_transition": 11, "fsm": 9,
            "草稿到终态": 9, "挂起恢复": 8, "打回重审": 7, "终态": 7, "触发条件": 6,
        },
        "data_shapes": ("state_machine", "lifecycle", "transitions"),
        "variants": "支持 3–8 个状态节点（initial 初始圆点 / normal / risk / terminal 双框终态，6–8 态自动双行 S 形）+ 2–16 条带 trigger/guard 胶囊的正向、回退与自环边。",
        "visual_encoding": "严格区分初始态、活跃态、风险挂起态与终态，以带标签有向边显性呈现状态跃迁触发条件与回退路径。",
        "anti_pattern": "多角色跨阶段交接用 ui.swimlane_flow；线性操作步骤用 ui.step_sequence；持续正反馈飞轮用 ui.cycle_loop。",
    },
    {
        "target": "ui.small_multiples", "kind": "ui_block", "family": "comparison_matrix",
        "label": "小倍图同尺度多面板对比（2–6 同刻度微图 · 柱/折线/偏差 + IBCS）",
        "keywords": {
            "小倍图": 12, "多面板": 10, "同尺度": 10, "同刻度": 10, "分面对比": 10, "多区域走势": 9,
            "多部门走势": 9, "多产线对比": 9, "small multiples": 12, "small_multiples": 12,
            "trellis chart": 10, "panel chart": 10, "并行微图": 9,
        },
        "data_shapes": ("small_multiples", "multi_panel", "faceted"),
        "variants": "支持 2–6 个面板强制共享同一 Y 轴尺度与参考基线，支持 bar/line/diverging 三形态及 IBCS scenario (actual/plan/forecast/prior_actual) 与 favorable_direction (higher/lower)。",
        "visual_encoding": "同尺微图彻底消灭意大利面折线图与尺度欺骗，单页一眼对比跨主体节奏与警戒基线。",
        "anti_pattern": "单主体内部占比用 ui.composition_bar；不同量纲指标严禁强塞同一 Y 轴。",
    },
    {
        "target": "ui.org_chart", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "弹性组织架构图（2–6 执行组 + 虚线协同顾问）",
        "keywords": {
            "组织架构": 9, "指挥部": 7, "汇报线": 7, "项目组": 5, "虚线": 6, "治理架构": 7,
            "分工架构": 6, "编制": 5, "团队结构": 7, "org": 7,
        },
        "data_shapes": ("org", "hierarchy"),
        "variants": "弹性支持顶层决策主体 + 左右 1–2 个虚线审计/监督顾问 + 2–6 个执行工作组卡片（含人数/负责人/图标）。",
        "visual_encoding": "实线明确上下级拍板权责，虚线隔离独立监督与协同边界。",
        "anti_pattern": "非人物/部门的议题多维拆解用 ui.tree_diagram 或 ui.mind_map。",
    },
    {
        "target": "ui.mind_map", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "弹性思维导图（3–8 枝 · 双翼 / 单侧右展）",
        "keywords": {
            "思维导图": 9, "脑图": 9, "发散": 6, "议题拆解": 7, "全景梳理": 6, "维度展开": 6,
            "能力全景": 6, "mindmap": 9, "mind_map": 9, "多维度": 4,
        },
        "data_shapes": ("mindmap", "radial", "issue_tree"),
        "variants": "弹性支持 3–8 条主干枝 + 二级叶节点；支持 variant='balanced'（居中双翼）与 variant='right'（左根向右逻辑树）双变式及节点图标。",
        "visual_encoding": "中心议题向分支辐射，仅高亮 1–2 条攻坚主干，迅速建立全局认知地图。",
        "anti_pattern": "严格量化加法拆解优先用 ui.tree_diagram 或 ui.budget_bridge。",
    },
    {
        "target": "ui.tree_diagram", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "MECE 树状拆解图（上→下 / 左→右）",
        "keywords": {
            "树状图": 9, "mece": 8, "指标拆解": 7, "因子拆解": 7, "归因树": 7, "目录树": 6,
            "分解": 5, "拆解树": 8, "tree": 7,
            "杜邦": 9, "roic": 8, "成本动因": 8, "必要条件": 7, "充分条件": 7, "三问": 7, "逻辑树": 8, "问题树": 8,
        },
        "data_shapes": ("tree", "hierarchy"),
        "variants": "支持 direction='top_down'（指标/治理树）与 direction='left_right'（横向议题树）双变式。",
        "visual_encoding": "树状父子连线保证拆解不重不漏（MECE）。",
        "anti_pattern": "条件是非判断用 ui.decision_tree；多因素问题溯源用 ui.fishbone_cause。",
    },
    {
        "target": "ui.pyramid_tiers", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "金字塔层级图（3–6 层分级/成熟度模型）",
        "keywords": {
            "金字塔": 9, "分层分级": 7, "客户分层": 7, "成熟度": 7, "梯度": 6, "塔尖": 6,
            "底座向上": 6, "大中小客": 6, "pyramid": 9,
            "配额": 6, "限额分级": 8, "阶梯配额": 8, "分层限额": 8, "分级授权": 7, "阶梯": 5, "三档": 6, "四档": 6,
        },
        "data_shapes": ("tiers", "pyramid"),
        "variants": "弹性支持 3–6 层梯形 + 右侧引线指标与动作卡片。",
        "visual_encoding": "自下而上宽度收敛直接传达“体量递减、价值密度递增”的分级结构。",
        "anti_pattern": "表达逐层流失转化率时改用 ui.funnel_flow；表达包含渗透圈层时改用 ui.onion_layers；若各层主要是精确配额/费用对照或真实数值占比，优先评估 ui.evidence_table 或 chart.ordered-bar。",
    },
    {
        "target": "ui.onion_layers", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "同心圆 / 洋葱圈层图（2–5 圈层 · TAM/SAM/SOM）",
        "keywords": {
            "同心圆": 9, "洋葱": 9, "圈层": 8, "tam": 8, "sam": 8, "som": 8, "渗透": 6,
            "核心圈": 7, "外延": 6, "护城河": 6, "生态圈": 6, "范围递进": 6,
            "核心与外延": 8, "由内向外": 8, "目标客群范围": 7, "试点到全量": 7, "分层渗透": 7,
        },
        "data_shapes": ("concentric", "scope"),
        "variants": "弹性支持 2–5 层底切同心圆 + 平滑三次贝塞尔 S 曲线引线 + 开放左轨说明卡。",
        "visual_encoding": "嵌套包含关系一眼标清全量市场、可触达盘面与一期核心落脚点。",
        "anti_pattern": "无包含关系的并行能力用 ui.hub_spoke。",
    },
    {
        "target": "ui.hub_spoke", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "中心核心 + 外围辐射图（2–6 辐射能力 + 图标）",
        "keywords": {
            "辐射": 7, "中心化": 6, "中枢": 6, "共享底座": 6, "一对多": 6, "多端协同": 6,
            "生态赋能": 5, "hub": 7, "一核多端": 8, "中心辐射": 8, "平台对外": 7, "多场景复用": 7,
        },
        "data_shapes": ("hub_spoke",),
        "variants": "2–6 个外围辐射卡片自适应排布，每个辐射端支持 semantic icon；3–6 端支持 variant='radial'|'orbital_burst'|'asymmetric_spotlight' 直切原生 κ-Curve 放射模板。",
        "visual_encoding": "顶部中心核向下辐射至外围业务端，凸显复用与统一底座。",
        "anti_pattern": "存在多主体网状互联或母子拆分边界时升级为 ui.entity_topology；存在输入→处理→输出转换用 ui.input_platform_output。",
    },
    {
        "target": "ui.kappa_flow_track", "kind": "ui_block", "family": "process_interaction",
        "label": "κ-Curve 曲线导流路径（3–6 阶段 S 形/弧形非矩形视线牵引 · 原生可编辑）",
        "keywords": {
            "曲线导流": 12, "用户跃迁": 11, "κ-curve": 12, "kappa": 12, "s形路径": 11, "弧形路径": 10,
            "跃迁路径": 11, "转化卡点": 9, "四步跃迁": 11, "视线导流": 11, "kappa_flow_track": 12,
        },
        "data_shapes": ("kappa_flow", "gaze_flow", "journey_curve"),
        "variants": "支持 variant='s_curve'|'arc_sweep'，3–6 阶段沿精确 G1/G2 κ-Curve 交替排布，单点高亮卡点/重点阶段。",
        "visual_encoding": "借完形连续性以光滑曲线引导视线从左向右推进，零压字零锯齿。",
        "anti_pattern": "严格按日历日期比例排期用 ui.gantt_roadmap 或 ui.interval_timeline。",
    },
    {
        "target": "ui.radial_focus_map", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "中心锚定辐射导流图（中心圆核 + κ-Curve 放射弧 + 3–6 战略引擎）",
        "keywords": {
            "中心发散": 12, "四大增长引擎": 12, "增长引擎": 11, "中心锚定": 12, "放射": 10, "辐射导流": 12,
            "获客中枢": 11, "radial_focus_map": 12, "发散引擎": 11,
        },
        "data_shapes": ("radial_focus", "growth_engines"),
        "variants": "中心高视觉重心圆核锁死 Hop 1，κ-Curve 放射弧左右展开 3–6 张战略引擎卡；支持 variant='standard'（高管标准）、'orbital_burst'（营销/发布放射+轨道环）与 'asymmetric_spotlight'（主攻卡 1.34× 焦距放大）。",
        "visual_encoding": "先锁中心再向外发散，精准控制受控视线干预次序。",
        "anti_pattern": "存在严格时间先后步骤改用 ui.kappa_flow_track。",
    },
    {
        "target": "ui.convergent_funnel_arc", "kind": "ui_block", "family": "process_interaction",
        "label": "多源汇聚破题图（2–5 痛点 → 光滑 S 曲线汇聚中枢平台 → 1–3 量化结果）",
        "keywords": {
            "多源汇聚": 12, "痛点汇聚": 12, "汇聚破题": 12, "汇聚导流": 12, "一体化平台": 9,
            "多因汇聚": 11, "convergent_funnel_arc": 12, "痛点破题": 10,
        },
        "data_shapes": ("convergent_arc", "pain_to_outcome"),
        "variants": "左侧 2–5 分散输入经单调光滑 S 曲线汇聚中枢平台支柱，再向右输出 1–3 项大数量化结果。",
        "visual_encoding": "左淡灰痛点 → 中深色中枢 → 右高亮结果，三段视觉重心递进闭合因果。",
        "anti_pattern": "纯费用加减拆解用 ui.budget_bridge。",
    },
    {
        "target": "ui.spatial_zone_canvas", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "非矩形空间隐喻分区图（分层原生多边形 · 战略屋/园区蓝图）",
        "keywords": {
            "空间隐喻": 12, "空间分区": 12, "分区蓝图": 11, "园区蓝图": 11, "非矩形": 10,
            "spatial_zone_canvas": 12, "建筑蓝图": 10, "房型分区": 11,
        },
        "data_shapes": ("spatial_zones", "spatial_metaphor"),
        "variants": "支持 metaphor='house'（屋顶+切角柱+地基）与 'campus_zones'（斜切多边形园区蓝图），seam-bleed 零缝隙原生分层。",
        "visual_encoding": "用建筑与空间分区几何隐喻编码顶层愿景、能力专区与共享底座。",
        "anti_pattern": "定量对比用 ui.ft_chart；精确核数用 ui.evidence_table。",
    },
    {
        "target": "ui.entity_topology", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "多主体关系拓扑图（2–8 实体 + 嵌套子单元 + 颜色/线型语义正交连线）",
        "keywords": {
            "关系拓扑": 10, "实体拓扑": 10, "多主体": 8, "单主体": 8, "双主体": 8, "母子公司": 8,
            "联络": 7, "关联图": 8, "互联": 7, "已关联": 7, "潜在关联": 7, "待建接口": 7,
            "系统集成": 7, "生态网络": 7, "合作方网络": 7, "entity_topology": 10, "topology": 6,
        },
        "data_shapes": ("entity_network", "network", "multi_entity"),
        "variants": "支持 2–8 个实体自由网格定位（支持宿主内嵌 1..4 个子单元 children）+ 0..16 条正交圆角连线；用箭头颜色（蓝/红/深灰）与线型（实线/虚线）+ 居中胶囊标注清晰区分连接状态，严禁叠画白板红蓝大圆圈。",
        "visual_encoding": "以投影实体卡片 + 颜色/线型双通道正交连线一眼看清主体归属、已通/待建/潜在边界与拆分变化。",
        "anti_pattern": "纯单中心一对多辐射用 ui.hub_spoke；需呈现全量 N×N 两两交叉状态时配 ui.relationship_matrix。",
    },
    {
        "target": "ui.dimension_compare", "kind": "ui_block", "family": "comparison_matrix",
        "label": "多维多对象横向对比图（2–5 对象 × 2–7 维度 · 5 点评分与语义徽标）",
        "keywords": {
            "多维对比": 10, "多维度": 8, "多事物对比": 9, "横向对比": 8, "方案对比": 7, "车型对比": 8,
            "产品线对比": 8, "模式对比": 8, "竞品对比": 8, "评分对比": 8, "优劣对比": 7,
            "dimension_compare": 10, "benchmark": 7,
        },
        "data_shapes": ("multi_dim_compare", "comparison", "benchmark"),
        "variants": "支持 2–5 个对象卡片 × 2–7 个维度行；单元格内嵌 5 点视觉评分（score）与语义状态胶囊（tag+tone），并对推荐/目标对象施以整列浅蓝高亮。",
        "visual_encoding": "横向一眼扫清各对象在同一维度下的强弱与状态，纵向读透单一对象完整画像。",
        "anti_pattern": "仅用于平行对象/方案的多维优劣横评（每行须是单一纯维度）；凡属「IF 触发情形 → THEN 处置与边界 → 审批归属」条件分级分流规则必须改用 ui.triage_flow；纯核算明细账用 ui.evidence_table。",
    },
    {
        "target": "ui.relationship_matrix", "kind": "ui_block", "family": "comparison_matrix",
        "label": "多事物两两关联 / 依赖映射矩阵（2–6 行 × 2–6 列 · 语义状态胶囊）",
        "keywords": {
            "关联矩阵": 10, "依赖矩阵": 9, "映射矩阵": 9, "两两关联": 9, "交叉关联": 8, "接口矩阵": 8,
            "raci": 8, "权责矩阵": 8, "协同矩阵": 8, "多事物关联": 9, "relationship_matrix": 10,
        },
        "data_shapes": ("adjacency_matrix", "dependency_matrix", "raci"),
        "variants": "支持 2–6 行 × 2–6 列非对称或 N×N 对称关联方阵（对角线 tone='self' 自动退灰），单元格以实/虚线语义胶囊区分已连通、确认待建、内部协作与暂不参与。",
        "visual_encoding": "以紧凑矩阵穷尽所有主体/系统间的两两交互边界，防遗漏隐性接口。",
        "anti_pattern": "需要直观呈现空间拓扑和宿主嵌套关系时优先用 ui.entity_topology。",
    },
    {
        "target": "ui.form_template", "kind": "ui_block", "family": "verbatim_artifact",
        "label": "原生可编辑申请表 / 审批单模板（真实单据样式 · 载体保真）",
        "keywords": {
            "申请单": 11, "申请表": 11, "审批单": 10, "审批表": 10, "表单模板": 11, "飞书审批": 9,
            "登记表": 9, "签核表": 9, "照搬表单": 12, "申请表样式": 12, "form_template": 12,
            "application form": 11, "approval form": 10, "form template": 11, "sign-off sheet": 9,
        },
        "data_shapes": ("form_template", "application_form", "verbatim_form"),
        "variants": "支持双栏/单栏真实企业单据样式（单据头、分节条、输入框、复选框组、虚线子选项+红标校注、多行输入区与嵌套签核/用量表），保留原稿全部字段而不强行抽象。",
        "visual_encoding": "以真实审批表单视觉样式直接呈现可上线填报结构，仅必填项标蓝、原稿错漏项标红提示校对。",
        "anti_pattern": "制度条文、跨部门流程步骤与方案论证必须转译为 swimlane_flow / dimension_compare / fork_paths 等图示，切勿借表单样式偷懒搬字。",
    },
    {
        "target": "ui.input_platform_output", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "输入 → 共享平台/核查机制 → 输出三段式管线（支持编号规则与状态标）",
        "keywords": {
            "输入输出": 8, "黑盒": 5, "加工": 5, "数据管道": 6, "生产链路": 7, "采集加工交付": 7,
            "三段式": 6, "ipo": 7, "材料输入": 7, "加工转化": 7, "产出物": 6, "数据进出": 7, "输入到产出": 8,
            "输入材料": 10, "初审": 9, "核查口径": 10, "五项口径": 10, "整改提醒": 9, "整改清单": 9, "输出清单": 9,
        },
        "data_shapes": ("ipo", "pipeline"),
        "variants": "左输入、中多模块处理平台、右交付产物，带原生序列箭头。",
        "visual_encoding": "三栏强对比清晰隔离原材料、核心引擎能力与最终交付物。",
        "anti_pattern": "存在多级条件分支用 ui.process_flow。",
    },
    # --- 5. Causal, Root Cause, Fork, Decision Tree ---
    {
        "target": "ui.fishbone_cause", "kind": "ui_block", "family": "causal_decision",
        "label": "鱼骨根因分析图（3–8 主骨 · Ishikawa）",
        "keywords": {
            "鱼骨": 9, "根因": 8, "溯源": 8, "归因分析": 7, "为什么": 5, "多因一果": 8,
            "人机料法环": 9, "病灶": 6, "复盘原因": 7, "ishikawa": 9, "fishbone": 9,
            "为什么卡壳": 8, "问题出在哪": 7, "失灵原因": 8, "深层原因": 7, "症结剖析": 7,
        },
        "data_shapes": ("root_cause", "fishbone"),
        "variants": "弹性支持 3–8 根上下斜向主骨汇向右侧鱼头问题指标，首要主因主骨标红凸显。",
        "visual_encoding": "多维原因汇流至单一核心后果，把散乱的抱怨收束成结构化根因。",
        "anti_pattern": "已知单一症结、需要对比两条处理方案后果时改用 ui.fork_paths。",
    },
    {
        "target": "ui.fork_paths", "kind": "ui_block", "family": "causal_decision",
        "label": "因果分岔图（现状 → 症结 → 2–3 条路径对比 → 结果）",
        "keywords": {
            "分岔": 8, "两条路": 7, "不处理会怎样": 8, "方案对比": 6, "路径对比": 7,
            "如果不": 6, "后果": 5, "权衡": 5, "利弊": 5, "二选一": 6, "fork": 8,
            "激励相容": 7, "囚徒困境": 7, "逆向选择": 7, "委托代理": 6, "外部性": 6, "破立": 7, "机会成本": 6, "不做代价": 8,
        },
        "data_shapes": ("alternatives", "cause_effect"),
        "variants": "支持 2–3 条路径、可选症结虚线框 cause、source/paths 语义图标，红/蓝清晰拉开反面风险与推荐路径。",
        "visual_encoding": "从同一现状与症结分叉出截然不同的行动与结果，迫使决策者直面不作为代价。",
        "anti_pattern": "有“假设前提 + 反方质疑拆驳”的测算辩论改用 ui.as_is_to_be；有多级是非条件闸门改用 ui.decision_tree。",
    },
    {
        "target": "ui.triage_flow", "kind": "ui_block", "family": "causal_decision",
        "label": "条件分级分流图（2–6 条互斥规则轨：触发情形 → 处置与边界 → 审批收口聚合）",
        "keywords": {
            "分级处置": 11, "分类处置": 11, "分级分流": 11, "条件分流": 11, "分流规则": 10,
            "按情形": 9, "四类情形": 10, "三类情形": 9, "触发情形": 10, "触发条件": 9,
            "处置策略": 9, "配额处置": 10, "审批权限": 8, "审批层级": 9, "审批收口": 10,
            "升级审批": 9, "分级授权": 9, "故障分级": 9, "工单分级": 9, "例外处理": 8,
            "triage": 11, "triage_flow": 12, "routing rule": 10, "tiered handling": 10,
            "tiered approval": 10, "escalation tier": 10, "trigger condition": 9, "disposal policy": 10,
        },
        "data_shapes": ("triage_rules", "tiered_routing", "if_then_rules"),
        "variants": "弹性支持 2–6 条互斥规则轨（左触发情形 → 中处置方案与时效边界 → 右审批收口），相邻同审批方自动竖向合并收束，天然兼容顶部 kpi_strip 组合与企业模板安全边距。",
        "visual_encoding": "左→右定向箭头严格编码 IF→THEN→Approver 因果流向，右栏归口合并一眼区分常规内审与红线升级。",
        "anti_pattern": "严禁将此类条件分级分流规则硬塞进平行对象横评矩阵 ui.dimension_compare；若仅有二元是非级联判断用 ui.decision_tree；多部门跨阶段交接流程用 ui.swimlane_flow。",
    },
    {
        "target": "ui.decision_tree", "kind": "ui_block", "family": "causal_decision",
        "label": "是非条件决策树（2–4 层二元闸门）",
        "keywords": {
            "决策树": 9, "二叉树": 9, "是非": 7, "闸门": 7, "准入条件": 7, "放行": 6,
            "熔断": 6, "排障": 6, "如果通过": 6, "decision_tree": 9,
        },
        "data_shapes": ("decision_tree", "rules"),
        "variants": "2–4 层二元判断节点 + 明确“是/否”分支连线 + 放行/熔断结论叶节点（可放右辅 38% 承接左主架构/预算）。",
        "visual_encoding": "把模糊的口头“看情况”固化为可执行的条件放行与止损熔断开关。",
        "anti_pattern": "3–6 条互斥情形的差异化处置与审批分流用 ui.triage_flow；多准则方案打分用 ui.decision_matrix。",
    },
    # --- 6. Conversion, Overlap, Quadrant, Matrix, Gap Bridge ---
    {
        "target": "ui.funnel_flow", "kind": "ui_block", "family": "positioning_conversion",
        "label": "漏斗转化图（3–8 层比例梯形 + 自动步进转化率）",
        "keywords": {
            "漏斗": 9, "转化率": 8, "流失": 7, "折损": 7, "筛选": 6, "清洗": 5, "留存": 6,
            "端到端转化": 8, "线索": 6, "激活": 5, "funnel": 9,
        },
        "data_shapes": ("funnel", "conversion"),
        "variants": "弹性支持 3–8 层非递增阶段，自动计算每步转化率与端到端总转化率，最大折损层标红定位。",
        "visual_encoding": "梯形宽度严格正比于真实数值，最陡缩窄处即主要流失瓶颈。",
        "anti_pattern": "非单调递减的多项独立占比改用 ui.composition_bar 或 chart.marimekko。",
    },
    {
        "target": "ui.venn_overlap", "kind": "ui_block", "family": "positioning_conversion",
        "label": "交集维恩图（2–3 集合重合定位）",
        "keywords": {
            "维恩": 9, "交集": 9, "重合": 8, "叠加": 6, "共同": 5, "多约束": 6, "甜蜜点": 7,
            "三要素": 6, "venn": 9, "三者兼具": 8, "同时满足": 7, "交叉地带": 8, "共性交集": 8, "平衡点": 6,
        },
        "data_shapes": ("sets", "overlap"),
        "variants": "支持 2 集合或 3 集合半透明叠加 + 中心高亮落脚点徽章。",
        "visual_encoding": "多圆重合区直观锁定同时满足多重硬条件的最小切入面。",
        "anti_pattern": "有严格大小包含关系用 ui.onion_layers。",
    },
    {
        "target": "ui.quadrant_matrix", "kind": "ui_block", "family": "positioning_conversion",
        "label": "2×2 连续坐标象限图（0–100 真实定位）",
        "keywords": {
            "象限": 9, "优先级": 6, "可行性": 6, "投入产出": 7, "速赢": 6, "坐标定位": 7,
            "波士顿": 5, "四象限": 8, "quadrant": 9,
        },
        "data_shapes": ("quadrant", "2d_continuous"),
        "variants": "按真实 0–100 连续坐标打点，支持气泡大小 size 与 focus_quadrant 重点象限高亮。",
        "visual_encoding": "连续二维坐标精准暴露项目群的聚集区与离群项。",
        "anti_pattern": "没有连续打分、只需按离散类别填卡片（如 SWOT / 4×4 风险格网）时改用 ui.value_matrix。",
    },
    {
        "target": "ui.value_matrix", "kind": "ui_block", "family": "positioning_conversion",
        "label": "弹性战略方格矩阵（2×2 SWOT 至 5×5 任意网格）",
        "keywords": {
            "swot": 9, "九宫格": 9, "矩阵": 7, "bcg": 8, "ge矩阵": 8, "风险矩阵": 8,
            "热力格": 7, "能力矩阵": 7, "方格": 7, "4x4": 8, "3x3": 8, "2x2": 7, "5x5": 8,
            "收益矩阵": 9, "博弈矩阵": 9, "纳什": 8, "激励矩阵": 8, "策略组合": 7, "payoff": 8,
        },
        "data_shapes": ("matrix", "grid"),
        "variants": "弹性支持 2×2、2×3、3×3、3×4、4×4、5×5 任意 M×N 离散网格（绝不强压成 2×2），每格支持 tone 高亮与语义图标。",
        "visual_encoding": "行×列离散交叉格网将定性分类清晰落位，焦点/高危格用色块压出主次。",
        "anti_pattern": "需逐行核对 5+ 属性列与否决项打分改用 ui.decision_matrix。",
    },
    {
        "target": "ui.bridge_gap", "kind": "ui_block", "family": "positioning_conversion",
        "label": "差距弥合桥图（现状 → 红标鸿沟 + 2–6 破局杠杆 → 目标）",
        "keywords": {
            "差距": 8, "鸿沟": 9, "弥合": 8, "破局": 7, "杠杆": 7, "从现状到目标": 8,
            "gap": 8, "短板": 6, "跨越": 6, "现状与目标": 7, "差在哪": 7, "补齐短板": 7, "如何跨越": 7, "能力缺口": 7, "瓶颈突破": 6,
        },
        "data_shapes": ("gap", "bridge"),
        "variants": "左现状卡 → 中央红标鸿沟 + 上方 2–6 根跨越杠杆卡 → 右目标卡。",
        "visual_encoding": "用物理桥梁跨越红标断层的视觉隐喻，把抽象的“差距与举措”瞬间具象化。",
        "anti_pattern": "强调假设前提与反方拆驳的测算论证改用 ui.as_is_to_be；纯数字加减桥改用 ui.budget_bridge。",
    },
    {
        "target": "ui.raci_matrix", "kind": "ui_block", "family": "comparison_matrix",
        "label": "RACI 权责分工矩阵（2–6 角色 × 2–8 活动 · 多表格皮肤）",
        "keywords": {
            "raci": 10, "权责矩阵": 9, "职责矩阵": 9, "分工矩阵": 8, "唯一终责": 8, "知会": 6, "accountable": 8,
        },
        "data_shapes": ("raci", "responsibility_matrix"),
        "variants": "支持 2..6 角色 × 2..8 活动 + table_style='full_grid_white'(黑框白底) / 'bottom_rule_white'(黑底线白底) / 'booktabs_academic' / 'header_solid_grid'。",
        "visual_encoding": "R/A/C/I 语义圆徽章将跨部门执行与唯一问责一目了然。",
        "anti_pattern": "强调时间先后与流转交接改用 ui.swimlane_flow。",
    },
    {
        "target": "ui.swot_grid", "kind": "ui_block", "family": "comparison_matrix",
        "label": "SWOT 战略四宫格（S/W/O/T + 7 种卡片皮肤）",
        "keywords": {
            "swot": 11, "优势劣势机会威胁": 10, "四宫格战略": 9, "内部优势": 7, "外部机会": 7,
        },
        "data_shapes": ("swot",),
        "variants": "经典 S/W/O/T 四象限，支持 solid_outline_white / bottom_rule_white / top_accent_white / soft_tinted_flat 等 7 种卡片皮肤。",
        "visual_encoding": "内部（优/短）× 外部（机/威）正交四象限与语义色标。",
        "anti_pattern": "需要连续 0–100 坐标打点排序改用 ui.quadrant_matrix。",
    },
    {
        "target": "ui.risk_heatmap", "kind": "ui_block", "family": "comparison_matrix",
        "label": "风险概率×影响热力矩阵（3×3 / 5×5 + 气泡落点 + 缓解清单）",
        "keywords": {
            "风险热力": 14, "风险矩阵": 13, "概率影响": 11, "概率与影响": 11, "高危风险": 8, "heatmap": 9, "风险评估矩阵": 14, "热力图": 9,
        },
        "data_shapes": ("risk_heatmap", "risk_matrix"),
        "variants": "支持 3×3 或 5×5 真实概率×影响坐标网格 + 1..12 编号气泡 + 右侧缓解清单。",
        "visual_encoding": "绿/黄/红分级风险热区与编号气泡直指最高优先缓解项。",
        "anti_pattern": "仅 1–3 条风险无二维评分时改用 ui.risk_mitigation_rows。",
    },
    {
        "target": "ui.maturity_ladder", "kind": "ui_block", "family": "schedule_plan",
        "label": "能力成熟度阶梯 L1–L5（抬升台阶 + 当前/目标水位标）",
        "keywords": {
            "成熟度": 10, "成熟度阶梯": 11, "l1": 7, "l5": 7, "水位": 7, "演进台阶": 8, "maturity": 10, "能力阶梯": 9,
        },
        "data_shapes": ("maturity", "ladder"),
        "variants": "3..5 级逐级抬升台阶 + current/target 水位胶囊 + 7 种卡片皮肤。",
        "visual_encoding": "阶梯高度直接编码成熟度跃迁，胶囊标明当前与目标跨度。",
        "anti_pattern": "具体日历排期改用 ui.gantt_roadmap。",
    },
    {
        "target": "ui.okr_cascade", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "OKR / 战略指标拆解树（O → KR 进度条 → 关键举措）",
        "keywords": {
            "okr": 11, "关键结果": 9, "目标拆解": 9, "指标树": 8, "战略解码": 9, "key result": 10,
        },
        "data_shapes": ("okr", "goal_cascade"),
        "variants": "1 顶层 Objective + 2..4 KR（含量化进度条与风险标）+ 底层举措，支持 7 种卡片皮肤。",
        "visual_encoding": "顶层目标垂直穿透至 KR 达成进度条与落地动作。",
        "anti_pattern": "人员汇报关系改用 ui.org_chart。",
    },
    {
        "target": "ui.service_blueprint", "kind": "ui_block", "family": "process_interaction",
        "label": "服务蓝图（客户/互动线/前台/可见线/后台/支撑系统）",
        "keywords": {
            "服务蓝图": 11, "blueprint": 10, "可见线": 10, "互动线": 9, "前台后台": 9, "客户旅程蓝图": 9,
        },
        "data_shapes": ("service_blueprint",),
        "variants": "2..6 阶段 × 2..4 层泳道 + 虚线互动线与可见线清晰标定体验与支撑断点。",
        "visual_encoding": "两条虚线边界直接暴露客户体验与后台支撑的脱节环节。",
        "anti_pattern": "纯内部跨部门审批交接改用 ui.swimlane_flow。",
    },
    {
        "target": "ui.vsm_flow", "kind": "ui_block", "family": "process_interaction",
        "label": "精益价值流图 VSM（信息流 + 工序箱 + 库存三角 + 锯齿周期线）",
        "keywords": {
            "价值流": 10, "vsm": 11, "精益": 8, "增值时间": 9, "lead time": 9, "等待库存": 8, "锯齿": 8, "节拍": 7,
        },
        "data_shapes": ("vsm", "value_stream_map"),
        "variants": "2..6 工序箱 + 顶部排程控制盒 + 库存三角 I + 底部锯齿形 Lead Time vs VA 时间线。",
        "visual_encoding": "瓶颈工序标红、库存三角标等待、底部锯齿直观对比增值效率。",
        "anti_pattern": "无周期与等待量化数据时改用 ui.chevron_flow。",
    },
    {
        "target": "ui.kanban_board", "kind": "ui_block", "family": "schedule_plan",
        "label": "看板状态列墙（2–5 列 · WIP 上限徽章 + 任务卡片）",
        "keywords": {
            "看板": 11, "kanban": 11, "wip": 9, "在制品": 8, "任务墙": 9, "待办进行中": 8, "阻塞项": 7,
        },
        "data_shapes": ("kanban", "status_board"),
        "variants": "2..5 状态列 + WIP 计数徽章 + 每列 1..5 张任务卡，支持 7 种卡片皮肤。",
        "visual_encoding": "按状态列并排呈现事项流动与阻塞积压点。",
        "anti_pattern": "需要严格日期轴与前后置依赖改用 ui.gantt_roadmap。",
    },
    {
        "target": "ui.option_cards", "kind": "ui_block", "family": "comparison_matrix",
        "label": "多方案/档位精选对比卡（2–4 列 · 核心数 + 勾选特性 + 推荐高亮）",
        "keywords": {
            "方案比选": 10, "档位对比": 10, "套餐对比": 10, "报价方案": 9, "三选一": 9, "二选一": 8, "推荐方案": 8, "pricing": 9, "option cards": 10,
        },
        "data_shapes": ("options", "pricing_tiers"),
        "variants": "2..4 方案列 + 大号核心数 + 勾选/叉号特性行 + 推荐高亮，支持 solid_outline_white / bottom_rule_white / dark_header_body 等 7 种皮肤。",
        "visual_encoding": "用推荐边框与勾选对照一眼区分最优方案与备选边界。",
        "anti_pattern": "超过 5 维度细项核对改用 ui.dimension_compare 或 ui.evidence_table。",
    },
    {
        "target": "ui.pros_cons_balance", "kind": "ui_block", "family": "causal_decision",
        "label": "利弊权衡 / 收益风险双栏天平（左正向 + 右负向 + 底部决策条）",
        "keywords": {
            "利弊": 10, "利弊权衡": 11, "优缺点": 9, "正反": 8, "收益与风险": 9, "pros and cons": 11, "权衡取舍": 9,
        },
        "data_shapes": ("pros_cons", "tradeoff"),
        "variants": "左正向收益 + 右成本风险双栏 + 底部唯一收口建议条，支持 7 种卡片皮肤。",
        "visual_encoding": "对称双栏把支持理由与风险阻力同时摊平，底条给出拍板结论。",
        "anti_pattern": "3 套以上多方案比选改用 ui.option_cards。",
    },
    {
        "target": "ui.organic_split_focus", "kind": "ui_block", "family": "argument_governance",
        "label": "有机 S 曲线双区聚焦图（左症结 + S 曲线分隔 + 贝塞尔视线牵引直指唯一动作）",
        "keywords": {
            "视线牵引": 13, "注意力牵引": 12, "有机曲线": 12, "曲线分隔": 12, "s曲线分隔": 13,
            "唯一破局": 10, "核心破局": 9, "瓶颈直指": 11, "organic split": 13, "attention guide": 12,
        },
        "data_shapes": ("problem_to_action", "focus_split"),
        "variants": "左 1..3 现状/症结卡 + S 曲线分隔 + 精确解析切线贝塞尔弧直指右区主动作卡，支持 7 种卡片皮肤。",
        "visual_encoding": "打破传统多栏均等视觉，用一条曲线强牵引听众视线落到唯一决策动作。",
        "anti_pattern": "多方案平权对比改用 ui.option_cards 或 ui.dimension_compare。",
    },
    {
        "target": "ui.milestone_wave", "kind": "ui_block", "family": "schedule_plan",
        "label": "波浪形里程碑 / S-Curve 演进图（光滑贝塞尔波浪或 S 型增长曲线）",
        "keywords": {
            "波浪里程碑": 13, "演进曲线": 12, "s曲线": 12, "s-curve": 13, "增长曲线里程碑": 12,
            "爬坡曲线": 11, "成熟度曲线": 11, "阶段演进波浪": 12, "milestone wave": 13, "拐点演进": 10,
        },
        "data_shapes": ("milestone_wave", "s_curve"),
        "variants": "3..6 里程碑；支持 wave 交替波浪与 s_curve 爬坡增长双变体 + 精确切线终箭与 7 种卡片皮肤。",
        "visual_encoding": "曲线斜率与上下错位卡片直观传递“筑基 → 拐点 → 扩张 → 稳态”势能。",
        "anti_pattern": "需严格日历比例或任务依赖时改用 ui.interval_timeline 或 ui.gantt_roadmap。",
    },
    {
        "target": "ui.issue_tree", "kind": "ui_block", "family": "hierarchy_structure",
        "label": "麦肯锡 MECE 横向议题树（核心矛盾 → 2–4 一级拆解 → 右对齐证据/动作）",
        "keywords": {
            "议题树": 13, "mece": 12, "mece拆解": 13, "逻辑拆解树": 12, "问题树": 12,
            "假设树": 12, "驱动因子拆解": 11, "issue tree": 13, "归因拆解树": 11,
        },
        "data_shapes": ("issue_tree", "mece_decomposition"),
        "variants": "左核心议题 + 中 2..4 MECE 一级分支 + 右对齐子假设/证据/责任动作列，支持 7 种卡片皮肤。",
        "visual_encoding": "左到右严格正交总线把顶层矛盾穷尽分解并直接落到最右端可执行动作。",
        "anti_pattern": "自由发散脑暴用 ui.mind_map；严格二元是非决策门用 ui.decision_tree。",
    },
    {
        "target": "ui.bpmn_gateway_flow", "kind": "ui_block", "family": "process_interaction",
        "label": "带菱形网关与 A* 避障回退环的规范 BPMN 流程图",
        "keywords": {
            "bpmn": 13, "菱形网关": 13, "互斥网关": 13, "并行网关": 13, "回退环": 11,
            "打回返工": 11, "驳回重审": 11, "条件分支流程": 10, "bpmn gateway": 13,
        },
        "data_shapes": ("bpmn", "gateway_flow"),
        "variants": "Start/End 事件 + XOR(×)/AND(+) 菱形网关 + 实时 A* 避障正交布线与回退虚线环，支持 5 种流程皮肤。",
        "visual_encoding": "用标准 BPMN 符号与零穿障 A* 回退环清晰表达条件分流与返工闭环。",
        "anti_pattern": "简单线性步骤用 ui.step_sequence；超过 3 角色跨部门泳道用 ui.swimlane_flow。",
    },
    {
        "target": "ui.causal_loop", "kind": "ui_block", "family": "causal_decision",
        "label": "带正负极性 +/- 与 R+/B- 核心的系统因果回路图",
        "keywords": {
            "因果回路": 13, "增强回路": 13, "调节回路": 13, "恶性循环": 12, "系统动力学": 12,
            "正负反馈": 11, "增长飞轮因果": 12, "causal loop": 13, "feedback loop": 12,
        },
        "data_shapes": ("causal_loop", "feedback_system"),
        "variants": "3..6 因果变量 + 中心 R+/B- 回路徽章 + de Casteljau 解析切线正负极性弧线。",
        "visual_encoding": "弧线极性（+/−/延迟）直击系统自我强化或恶化的根因机制。",
        "anti_pattern": "普通顺序循环步骤用 ui.cycle_loop；整份汇报曲线页严控 ≤2 页。",
    },
    {
        "target": "ui.executive_dashboard", "kind": "ui_block", "family": "argument_governance",
        "label": "一页纸高管 RAG 信号灯驾驶舱（KPI + 红黄绿状态 + 升级栏）",
        "keywords": {
            "驾驶舱": 12, "红黄绿": 12, "rag": 12, "信号灯": 12, "高管驾驶舱": 13,
            "周报总览": 11, "月报盘面": 11, "健康度总览": 11, "executive dashboard": 13,
        },
        "data_shapes": ("rag_dashboard", "status_overview"),
        "variants": "顶 2..4 KPI + 中 2..6 条 RAG 信号灯行 + 底部唯一升级阻塞求助栏。",
        "visual_encoding": "高管 10 秒先看顶部大数、再扫红黄绿灯、最后拍板底部升级项。",
        "anti_pattern": "仅展示 3 项无红黄绿状态的纯指标时直接用 ui.kpi_strip。",
    },
    {
        "target": "ui.governance_escalation", "kind": "ui_block", "family": "argument_governance",
        "label": "分级授权与升级路径图（L1–L4 阶梯授权 + 阈值 + SLA）",
        "keywords": {
            "分级授权": 13, "升级路径": 13, "授权阶梯": 13, "审批权限分级": 12, "l1到l4": 12,
            "应急升级": 11, "escalation ladder": 13, "authority escalation": 13,
        },
        "data_shapes": ("escalation_ladder", "authority_tiers"),
        "variants": "3..4 级阶梯卡片（层级/角色/额度阈值/SLA/职责）+ 阶梯升级箭头 + 底部复核闭环。",
        "visual_encoding": "阶梯高度直接编码授权等级与升级成本，边界阈值一目了然。",
        "anti_pattern": "跨角色逐活动权责表改用 ui.raci_matrix；互斥条件分流改用 ui.triage_flow。",
    },
    {
        "target": "ui.data_lineage_flow", "kind": "ui_block", "family": "hierarchy_structure",
        "label": "端到端数据/系统血缘流向图（3–4 层多对多 S 曲线血缘）",
        "keywords": {
            "数据血缘": 13, "系统血缘": 13, "端到端数据流": 12, "上下游血缘": 13, "数据链路": 12,
            "指标溯源": 12, "data lineage": 13, "lineage flow": 13,
        },
        "data_shapes": ("data_lineage", "layered_flow"),
        "variants": "3..4 架构层 × 每层 1..5 节点 + 多对多 S 曲线解析切线血缘连线与重点/风险高亮。",
        "visual_encoding": "光滑分层连线把复杂多对多源→平台→消费关系梳理得清清爽爽。",
        "anti_pattern": "纯静态模块盘点改用 ui.business_capability_map；单线三步用 ui.input_platform_output。",
    },
    # --- 7. Argument, Governance, Status, Cycle, Composition ---
    {
        "target": "ui.as_is_to_be", "kind": "ui_block", "family": "argument_governance",
        "label": "As-Is / To-Be 现状与目标对比论证图（5 变式自适应）",
        "keywords": {
            "as is": 9, "as-is": 9, "to be": 9, "to-be": 9, "假设": 8, "预期": 6,
            "如果按建议": 8, "对比论证": 8, "改善前后": 8, "现状与目标": 9, "改革前后": 8,
            "现状对比": 7, "破立结合": 8, "沉没成本": 6, "交易成本": 6,
        },
        "data_shapes": ("before_after", "hypothesis"),
        "variants": "内置 5 种变式（bridge_3col / compact_stack / metric_delta_split / dimension_rows / step_bridge + auto），支持可选中性前提边界条 boundary_strip（不在正式 PPT 硬塞反方质疑栏）。",
        "visual_encoding": "清晰对照现状基线、干预杠杆与目标态收益，并交代关键前提边界。",
        "anti_pattern": "纯数值费用加减拆解（如 1700→-907→793）改用 ui.budget_bridge；多行多列精确前后费用核算改用 ui.kpi_strip + ui.evidence_table。",
    },
    {
        "target": "ui.decision_ask", "kind": "ui_block", "family": "argument_governance",
        "label": "四要件决策与升级协助卡",
        "keywords": {
            "拍板": 9, "决策": 8, "审批": 7, "请求": 7, "支持": 6, "升级": 6, "协助": 6,
            "需确定": 8, "同意": 5, "定夺": 8, "不决影响": 8, "decision_ask": 9,
        },
        "data_shapes": ("decision", "ask"),
        "variants": "严格按书面议论体四要件（选项与推荐 / 不决影响 / 决策方与截止时点）呈现 1–3 项拍板事项 + 下方 0–2 项升级协助条。",
        "visual_encoding": "删掉客套话，把每个请求的选项、不决后果和死线并排摆上桌面。",
        "anti_pattern": "方案还没论证清楚时不要直接上决策卡，先用 ui.fork_paths 或 ui.as_is_to_be 展开论证。",
    },
    {
        "target": "ui.status_track", "kind": "ui_block", "family": "argument_governance",
        "label": "状态轨道（总体受控 + 唯一瓶颈红标 · 横/纵自适应）",
        "keywords": {
            "整体受控": 8, "周报": 6, "月报": 6, "进度总览": 8, "整体进度": 8, "项目进度": 8,
            "推进进度": 8, "当前进展": 7, "进展状态": 8, "风险跟踪": 7, "盘面": 6, "红绿灯": 7,
            "健康度": 7, "卡点定位": 6, "status": 6,
        },
        "data_shapes": ("status", "portfolio"),
        "variants": "3–10 个事项自动按 done/active/risk 分组计数；在左辅窄栏（≤560px）自动切竖向盘面锚搭配右主甘特或分岔图。",
        "visual_encoding": "受控项黑灰退居背景、唯一阻塞项红标加 callout，2 秒交代“总体稳不稳、风险在哪”。",
        "anti_pattern": "非进度/状态/风险追踪页严禁使用（会自动硬编码「已完成/推进中/风险 N 项」）；并列概念/文化解读改用 ui.card_grid；需要看跨月持续条长与延期天数改用 ui.gantt_roadmap。",
    },
    {
        "target": "ui.cycle_loop", "kind": "ui_block", "family": "argument_governance",
        "label": "循环飞轮图（3–8 阶段顺时针环 / 四角高管卡片飞轮）",
        "keywords": {
            "飞轮": 9, "循环": 8, "pdca": 9, "持续迭代": 8, "正反馈": 8, "回灌": 7, "复盘演进": 7,
            "闭环机制": 7, "cycle": 8, "激励循环": 9, "四维闭环": 9, "四大文化": 8,
        },
        "data_shapes": ("cycle", "loop"),
        "variants": "弹性支持 3–8 阶段顺时针环；四阶段高管机制强烈推荐 variant='executive_cards'（四角深色顶栏编号卡 + 右上胶囊 tag + 短虚线辐条 + 中心核与顺时针蓝弧轨道）。",
        "visual_encoding": "环形连线天然表达首尾相接、持续正反馈的机制。",
        "anti_pattern": "有明确起点终点的一次性项目改用 ui.step_sequence 或 ui.chevron_flow。",
    },
    {
        "target": "ui.anchor_feature_grid", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "左锚点里程碑卡 → 标注箭头 → 右 2×2 编号特性卡",
        "keywords": {
            "平台定位": 10, "开放节点": 10, "上线节点": 9, "核心功能": 8, "四大能力": 9, "特性总览": 9,
            "功能介绍": 8, "里程碑特性": 10, "背景介绍": 7, "anchor_feature_grid": 12,
        },
        "data_shapes": ("anchor_features", "platform_overview"),
        "variants": "左锚点深蓝顶栏主卡（含时间/里程碑高亮条）→ 带标注方向箭 → 右 2–4 张带左色条编号特性卡（支持 compact/max_height 与顶部时间线上下组合）。",
        "visual_encoding": "左侧锁死定位与开放前提，单箭头展开右侧四大核心特性，避免退化为扁平分节文本墙。",
        "anti_pattern": "严格先后步骤改用 ui.step_sequence；多对象横评改用 ui.dimension_compare。",
    },
    {
        "target": "ui.equation_synthesis", "kind": "ui_block", "family": "causal_decision",
        "label": "构成公式推演（A + B → C）+ 可选 1→N 正交分支工作路线",
        "keywords": {
            "构成": 9, "组成": 9, "公式": 9, "合成": 8, "底座加能力": 10, "技能加知识": 10,
            "工作目标": 8, "工作抓手": 8, "三大抓手": 8, "equation_synthesis": 12, "能力构成": 10,
        },
        "data_shapes": ("formula_synthesis", "composition_roadmap"),
        "variants": "上区 A (+) B (→) C 能力/系统构成公式 + 可选下区 阶段①→阶段②→1→N 正交总线分支路线图。",
        "visual_encoding": "用加号与箭头公式把抽象概念拆成可落地部件，再借正交总线自然引出后续各条工作主线。",
        "anti_pattern": "纯金额增减计算改用 ui.budget_bridge；组织上下级汇报线改用 ui.org_chart。",
    },
    {
        "target": "ui.bipolar_watershed", "kind": "ui_block", "family": "argument_governance",
        "label": "双极对抗分水岭图（左正例 / 右警示 → 居中双向箭 → 收敛目标框）",
        "keywords": {
            "双刃剑": 12, "正反": 10, "正面与反面": 11, "正反案例": 11, "积极作用与安全风险": 12,
            "机遇与风险": 10, "推广与安全": 11, "正向与警示": 11, "双轨宣贯": 10, "双向箭头": 11,
            "bipolar_watershed": 13, "安全风险警示": 9,
        },
        "data_shapes": ("bipolar_watershed", "double_edged", "positive_vs_risk"),
        "variants": "左 1–4 张蓝标 KPI 正面案例卡 + 右 1–4 张红标 KPI 风险警示卡 → 居中纯色扁平双向对抗分水岭箭（零渐变）→ 向下收敛因果箭 → 底部深色双轨目标框。",
        "visual_encoding": "以强张力双极对抗构图同步呈现机遇与底线，并沿顺向因果箭头收束到底部行动承诺。",
        "anti_pattern": "三套及以上候选方案比选用 ui.option_cards；极简短条利弊权衡用 ui.pros_cons_balance。",
    },
    {
        "target": "ui.chat_dialogue", "kind": "ui_block", "family": "process_interaction",
        "label": "真实气泡对话窗（支持右侧编号虚线箭头能力映射栏）",
        "keywords": {
            "对话": 10, "群内": 9, "群聊": 11, "聊天": 10, "气泡": 10, "提示词示范": 9, "交互演示": 10, "交互": 8,
            "问答场景": 9, "主动提醒": 8, "场景演示": 8, "能力映射": 10, "依托能力": 9, "对话示意": 10, "chat_dialogue": 12, "能做什么": 8,
        },
        "data_shapes": ("dialogue", "chat_mapping", "interactive_demo"),
        "variants": "左真实气泡对话窗（含用户提问/AI回复/红色主动预警卡）+ 可选右侧 mapping_panel（自动绘制 ①..④ 水平虚线箭头与对应能力映射卡，消灭孤岛断链）。",
        "visual_encoding": "左具象交互实况、右抽象能力映射，通过编号虚线箭头一一对齐，一秒读懂能做什么。",
        "anti_pattern": "系统级接口调用时序用 ui.sequence_diagram；纯制度对照表用 ui.evidence_table。",
    },
    {
        "target": "ui.folder_anatomy", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "目录与 Skill 文件夹解剖图（自动算宽 · 防裁切）",
        "keywords": {
            "文件夹": 11, "目录结构": 11, "目录解剖": 11, "skill目录": 11, "文件树": 10,
            "代码目录": 9, "folder_anatomy": 12,
        },
        "data_shapes": ("directory_tree", "file_anatomy"),
        "variants": "左侧根目录主块 + 正交连线 + 2–5 行自动测宽文件名胶囊与职责说明。",
        "visual_encoding": "按最长文件名自动算宽，清晰拆解配置/模板/引用分层目录。",
        "anti_pattern": "多层复杂组织架构改用 ui.org_chart。",
    },
    {
        "target": "ui.two_phase_loop", "kind": "ui_block", "family": "process_interaction",
        "label": "两阶段小步对抗验证工作流（含折返修订与重验环）",
        "keywords": {
            "两阶段": 10, "对抗审查": 11, "小步循环": 11, "小步验证": 11, "人机协作闭环": 10,
            "复验闭环": 10, "two_phase_loop": 12,
        },
        "data_shapes": ("two_phase_loop", "iterative_review"),
        "variants": "上区阶段①需求对齐与折返修订 + 下区阶段②小步执行/跨窗对抗复查/红虚线重验循环。",
        "visual_encoding": "上下两阶段清晰隔离前置对齐与小步增量迭代，内置遮罩防虚线穿字。",
        "anti_pattern": "简单线性 3–5 步用 ui.step_sequence；简单四阶段飞轮用 ui.cycle_loop。",
    },
    {
        "target": "ui.digital_tree", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "非对称曲线能力全景数字树（树根 + 4–8 枝干 + 卫星节点）",
        "keywords": {
            "能力树": 11, "数字树": 12, "世界树": 12, "生态图谱": 10, "全景树": 11,
            "根基与枝干": 10, "digital_tree": 12,
        },
        "data_shapes": ("capability_tree", "ecosystem_tree"),
        "variants": "底层 2–4 项共享数字根基向上生长 4–8 项非对称弧线能力枝干，支持 monochrome/polychrome 两种平权配色。",
        "visual_encoding": "用自然树形弧线表达共享根基滋养多维应用场景的整体生态全景。",
        "anti_pattern": "严格先后流程改用 ui.step_sequence；精确数据占比改用 ui.ft_chart。",
    },
    {
        "target": "ui.paired_evidence_card", "kind": "ui_block", "family": "structure_hierarchy",
        "label": "1 对 1 图证配对同构卡（多列自动上文下图 context_top）",
        "keywords": {
            "实景截图": 11, "实景图证": 11, "实景图": 10, "界面截图": 10, "看板截图": 10, "三端视图": 12,
            "一源三端": 12, "三个视图": 11, "多端视图": 11, "同步视图": 10, "办公场景图证": 10, "图证配对": 11, "paired_evidence_card": 12,
        },
        "data_shapes": ("paired_screenshots", "visual_evidence"),
        "variants": "1–4 项实拍/界面截图与同构说明卡原子绑定；columns>=2 时默认 orientation='context_top'（上文卡 + 下全宽清晰大图，遵循先文后图认知序）。",
        "visual_encoding": "同组锁定一致顶条与徽标样式，彻底告别压扁邮票图与跨卡风格分裂。",
        "anti_pattern": "纯照片拼贴无分项说明改用 ui.image_gallery。",
    },
    {
        "target": "ui.structured_list_card", "kind": "ui_block", "family": "argument_governance",
        "label": "宏观容器 + 微观编号粗导语双层要点卡",
        "keywords": {
            "编号要点": 9, "核心举措": 8, "改善成效": 9, "宣贯要点": 9, "双层卡片": 9,
            "structured_list_card": 12,
        },
        "data_shapes": ("structured_points", "numbered_list"),
        "variants": "2–6 条带 01/02 徽标 + 粗体导语 + 浅灰详述 + 细分隔线的双层结构卡，支持 header_style='bar'|'dark_banner'|'tinted_bar' 与 columns=1..3。",
        "visual_encoding": "为长要点建立 3 秒扫读锚点，比扁平 callout_banner 层次清晰 3 倍。",
        "anti_pattern": "有因果或流程箭头关系时优先用图示拓扑而非静态要点卡。",
    },
    {
        "target": "ui.section_band", "kind": "ui_block", "family": "argument_governance",
        "label": "同级脊线齐平分节带（支持 entries 多列网格与子积木嵌套）",
        "keywords": {
            "分节脊线": 10, "并列大节": 9, "section_band": 12,
        },
        "data_shapes": ("section_band", "grouped_sections"),
        "variants": "锁定一/二/三左脊线与统一下距；entries 支持 columns=2..4 自动网格；items 可嵌套任意子积木。",
        "visual_encoding": "保证多节同页或左右分栏的标题基线齐平，避免视觉零散。",
        "anti_pattern": "严禁单页纯堆叠 ≥3 条 section_band 文本带导致拓扑退化（必配至少一个真实图示/图表/图证）。",
    },
    {
        "target": "ui.composition_bar", "kind": "ui_block", "family": "quant_compare",
        "label": "构成比例条（严格加总校验 · 横/纵自适应）",
        "keywords": {
            "构成": 7, "占比": 7, "比例": 6, "占大头": 7, "结构": 5, "盘子": 6, "份额": 6,
            "全局分量": 7, "composition": 8,
        },
        "data_shapes": ("parts_of_whole", "proportion"),
        "variants": "严格校验分项之和等于 total；在左辅窄栏自动切竖向全局定位条，与右主因果/方案解剖组成“整体与局部”双拓扑页。",
        "visual_encoding": "单条 100% 长度切分，仅 1 项主要矛盾着色，比饼图更易读占比差。",
        "anti_pattern": "需要同时看“地区×产品”二维面积占比改用 ui.ft_chart (chart.marimekko)；有正负增减过程改用 ui.budget_bridge。",
    },
    {
        "target": "ui.budget_bridge", "kind": "ui_block", "family": "quant_compare",
        "label": "预算/利润瀑布桥（think-cell 堆叠瀑布 + 括号 + 净差额）",
        "keywords": {
            "瀑布": 9, "预算": 7, "增减": 8, "期初": 7, "期末": 7, "净节省": 10, "净省": 10, "节省": 8,
            "利润桥": 9, "成本桥": 9, "费用桥": 10, "降本桥": 10, "变动拆解": 8, "摊算链": 11,
            "费用摊算": 10, "差额桥": 10, "降到": 8, "降至": 8, "立项金额": 6, "waterfall": 9, "bridge": 6,
            "现金流桥": 9, "利润现金": 9, "三表": 8, "权责": 7, "应收占款": 8, "经营杠杆": 7, "毛利桥": 9, "盈亏平衡": 7,
        },
        "data_shapes": ("waterfall", "delta_bridge"),
        "variants": "支持 stacked segments（首尾堆叠构成）、brackets 跨列括弧、comparisons 多级净差额与 Excel/CSV `refresh` 动态刷数。",
        "visual_encoding": "正负阶梯直观拆解从起点到终点的每一笔真实增减贡献。",
        "anti_pattern": "只有静态单期构成无增减变动时改用 ui.composition_bar。",
    },
    # --- 7b. Editorial Illustration Backdrop Blocks (4 Dual-Track Blocks) ---
    {
        "target": "ui.hero_backdrop", "kind": "ui_block", "family": "editorial_illustration",
        "label": "大气原画/概念底图 + WCAG 高对比遮罩封面/章节页",
        "keywords": {
            "封面底图": 12, "章节底图": 12, "低多边形封面": 12,
            "视觉海报": 11, "品牌封面": 11, "发布封面": 11, "活动开场": 10, "hero_backdrop": 13,
            "定调封面": 10, "愿景封面": 10, "几何封面": 11,
        },
        "data_shapes": ("cover_backdrop", "editorial_hero"),
        "variants": "支持满幅概念原画/SVG 底图 + 自动 WCAG AA >=4.5 半透明遮罩（scrim_side='left'|'right'|'bottom'），无锁定母版时可作封面或章节定调页。",
        "visual_encoding": "以满幅低噪原画定调封面与章节氛围，半透明高对比遮罩锁定主标题可读性。",
        "anti_pattern": "已启用锁定企业母版（Theme Pack）时严禁用 hero_backdrop 覆盖母版封面壳；正文数据页禁用满屏底图。",
    },
    {
        "target": "ui.editorial_split", "kind": "ui_block", "family": "editorial_illustration",
        "label": "杂志级图文分栏插画页（论点卡 + 概念插画缓冲）",
        "keywords": {
            "营销宣传": 11, "产品推广": 11, "品牌故事": 11, "活动推介": 11, "图文分栏": 11,
            "插画缓冲": 12, "视觉缓冲": 12, "场景插画": 11, "宣传册": 10, "路演故事": 10,
            "editorial_split": 13, "概念插画": 10,
        },
        "data_shapes": ("editorial_split", "illustration_split", "campaign_story"),
        "variants": "非对称左右图文分栏（如 55:45），左侧 1–5 张结构化论点卡，右侧承载圆角满幅或留白概念插画。",
        "visual_encoding": "在营销/推广/活动或高管高密度信息页中用一幅克制概念插画降低认知疲劳并建立画面记忆锚。",
        "anti_pattern": "高管汇报中严禁 AI 静默插入——须先给出 2–3 套样式提案获用户确认后再启用；严禁替代定量图表或财务核对表。",
    },
    {
        "target": "ui.annotated_illustration", "kind": "ui_block", "family": "editorial_illustration",
        "label": "无字剖面原画 + 引擎自动排布原生引线批注图",
        "keywords": {
            "剖面拆解": 12, "原画批注": 12, "产品结构拆解": 12, "软硬协同示意": 11, "机理插画": 11,
            "带引线插画": 12, "工业设计拆解": 11, "annotated_illustration": 13, "图解拆解": 10,
        },
        "data_shapes": ("cutaway", "annotated_art", "mechanism_illustration"),
        "variants": "原画保持零拥挤文字，引擎按归一化锚点 [ax, ay] 自动纵排原生 PowerPoint 批注卡并绘零交叉矢量引线。",
        "visual_encoding": "将复杂产品/软硬协同或抽象系统剖面视觉化，文字外置保证 PowerPoint 100% 原生可改。",
        "anti_pattern": "纯数据对比/费用拆解改用 ui.ft_chart / ui.budget_bridge；高管汇报须先提案征得确认。",
    },
    {
        "target": "ui.spot_card_grid", "kind": "ui_block", "family": "editorial_illustration",
        "label": "微插画概念卡片网格（2–4 列营销/品牌亮点画册）",
        "keywords": {
            "微插画卡片": 12, "概念插图网格": 12, "品牌亮点插画": 11, "营销卖点插画": 12,
            "活动亮点画册": 11, "spot_card_grid": 13,
        },
        "data_shapes": ("spot_cards", "illustrated_highlights"),
        "variants": "2–4 列统一高度微插画槽 + 原生标题/指标/要点；插画内严禁嵌 <text>。",
        "visual_encoding": "适合营销卖点、品牌主张或活动亮点展示，以风格统一的微插画增强视觉辨识度。",
        "anti_pattern": "普通行政/党建/纯文字要点清单严禁硬画深底简笔画，直接改用 ui.card_grid + 内置语义图标。",
    },
    # --- 8. High-Value FT Visual Vocabulary 68 Quantitative Charts (via ui.ft_chart) ---
    {
        "target": "ui.ft_chart", "ft_asset": "chart.marimekko", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 马赛克梅克图（chart.marimekko · 双维体量×结构占比）",
        "keywords": {
            "马赛克": 11, "梅克": 11, "marimekko": 12, "双维占比": 14, "双维": 10, "大区产品": 10,
            "体量": 7, "产品结构": 8, "体量与结构": 10, "市场份额结构": 10, "毛利结构": 8, "地区产品": 8,
        },
        "data_shapes": ("two_dim_share", "marimekko", "parts_of_whole"),
        "variants": "列宽编码大类体量（自动标顶合计与宽度%）、列内高度编码细分构成；支持 diff/bracket 标注与 highlight_categories。",
        "visual_encoding": "用矩形面积同时呈现“谁盘子大”和“内部怎么构成”，咨询公司最经典双维分析图。",
        "anti_pattern": "只有单一维度占比时用 ui.composition_bar 或 chart.bar。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.stacked-column-bar", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 堆叠柱状图 + think-cell 复合增长/括号/公式条（chart.stacked-column-bar）",
        "keywords": {
            "堆叠": 8, "cagr": 9, "复合增长": 9, "多年构成": 8, "逐年收入": 7, "同比": 5,
            "总量与结构": 8, "柱图": 5, "年度趋势": 6, "公式": 5,
        },
        "data_shapes": ("time_series", "stacked_categories", "magnitude"),
        "variants": "全套 think-cell 增强：show_totals + show_values + legend_position='top'/'direct' + cagr/diff/bracket 标注 + target/average 参考线 + formulas 统计公式条。",
        "visual_encoding": "柱高看总量跃迁（配 CAGR 箭头）、段高看结构演进（配行内直标与底部公式条）。",
        "anti_pattern": "超过 6 个系列会导致色块碎片化，应合并长尾为“其他”或改用 chart.small-multiples。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.scatterplot", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 散点回归图 + OLS 趋势线与 R²（chart.scatterplot）",
        "keywords": {
            "散点": 9, "相关": 8, "回归": 9, "趋势线": 8, "r2": 8, "相关性": 8, "线性关系": 8,
            "双变量": 7, "离群": 7, "正相关": 8, "负相关": 8, "scatter": 9,
            "scatterplot": 11, "scatter plot": 11, "scatter chart": 11,
            "混杂因子": 8, "因果推断": 7, "边际递减": 7, "弹性": 6, "r²": 8,
        },
        "data_shapes": ("correlation", "xy_scatter"),
        "variants": "在 data 下声明 point_labels、reference_lines 和 formulas。线性回归用 reference_lines 数组项 {kind: 'linear_trend', show_equation: true}，自动计算 OLS 直线，常量 y 的 R² 未定义。",
        "visual_encoding": "X/Y 双连续数值直接验证变量间因果假设与回归拟合度，离群异常点无处遁形。",
        "anti_pattern": "需增加第三个气泡面积维度时改用 chart.bubble；定性优先级评估改用 ui.quadrant_matrix。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.slope", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 坡度变化图（chart.slope · 两期排名与幅度对比）",
        "keywords": {
            "坡度": 9, "两期对比": 9, "前后变化": 8, "去年今年": 7, "跃迁": 7, "排名变化": 7,
            "升降": 6, "slope": 9, "q1到q4": 6,
            "辛普森": 9, "分层反转": 9, "双重差分": 8, "difference-in-differences": 10, "did analysis": 10, "did模型": 10, "对照组": 7,
        },
        "data_shapes": ("two_period", "ranking_change"),
        "variants": "左右两轴直连多主体起止点，斜率直观暴露谁冲得最快、谁掉队最狠，支持 highlight_categories。",
        "visual_encoding": "用连线斜率和交叉直接编码“变化速度”与“位次反超”，比分组柱图直观 3 倍。",
        "anti_pattern": "超过 2 个时间点改用 chart.line 或 chart.bump（排名图）。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.diverging-bar", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 正负偏差条形图（chart.diverging-bar · 超支/结余/盈亏偏差）",
        "keywords": {
            "偏差": 9, "正负": 8, "超支": 8, "结余": 7, "盈亏": 7, "净增减": 7, "达成差": 8,
            "满意度": 7, "nps": 8, "蝴蝶图": 8, "diverging": 9,
        },
        "data_shapes": ("deviation", "positive_negative"),
        "variants": "零轴居中，正向与负向双向延展，配合 highlight_categories 聚焦最大偏离项。",
        "visual_encoding": "双向延展瞬间分离“正贡献/达标项”与“拖后腿/超支项”。",
        "anti_pattern": "全部为正数排名时改用 chart.lollipop 或 chart.bar。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.bullet", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 子弹达标图（chart.bullet · 实际值 vs 目标线与优中差区间）",
        "keywords": {
            "子弹图": 9, "达标": 8, "目标达成": 9, "kpi达成": 9, "完成率": 7, "考核": 6,
            "预算执行": 7, "bullet": 9, "目标线": 7, "进度达标": 8, "目标对比实际": 9, "指标完成情况": 8,
        },
        "data_shapes": ("target_vs_actual", "kpi_progress"),
        "variants": "内置目标竖线、实际实心条与背景定性区间（差/中/优），一页浓缩多条业务线考核实况。",
        "visual_encoding": "比传统仪表盘省 70% 空间，一眼对比各团队距硬目标的缺口。",
        "anti_pattern": "只需要 3 个单值大字摘要时直接用 ui.kpi_strip（自带 progress + target_mark）。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.sankey", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 桑基流量守恒图（chart.sankey · 资金/流量/客群多级流向）",
        "keywords": {
            "桑基": 11, "流向": 9, "去向": 9, "资金流": 9, "物料流": 9, "流量分发": 9, "渠道归因": 8,
            "转化路径": 7, "守恒": 8, "成本去向": 9, "配额分配": 9, "sankey": 11,
            "ai用量": 10, "用量去向": 11, "用量流向": 11, "点数流向": 11, "算力流向": 11,
            "资源流向": 10, "token去向": 11, "额度流向": 11, "预算流向": 10, "用量分配": 9,
        },
        "data_shapes": ("flow_quant", "sankey"),
        "variants": "高管级原生矢量桑基图：多轮重心法防交叉排序 + 端口有序半透明贝塞尔丝带（零渐变）+ 阶段列头 stage_labels + 单位/占比双行标 + tone/highlight_categories 语义焦点 + 可选 balance_mode='auto_residual' 显性标出损耗/未分配残差，默认严守无环与中间守恒。",
        "visual_encoding": "多对多带权流向，清晰呈现资金/流量/人员从来源到去向的分流与汇集。",
        "anti_pattern": "单链条单调递减筛选用 ui.funnel_flow；无数值权重的流程用 ui.process_flow。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.lollipop", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 棒棒糖排序图（chart.lollipop · 清爽长名单排名对比）",
        "keywords": {
            "排名": 8, "排行": 8, "top": 7, "倒数": 7, "大区对比": 7, "门店排名": 8,
            "长名单": 7, "棒棒糖": 9, "lollipop": 9, "排序": 7, "各部门得分": 8, "各单位排名": 9,
        },
        "data_shapes": ("ranking", "categories"),
        "variants": "细茎 + 圆点消除粗条墨水感，支持 highlight_categories 高亮首位/末位异常与 average/target 参考线。",
        "visual_encoding": "高数据-墨水比，非常适合 6–15 项排名对比而不显沉重。",
        "anti_pattern": "需要对比两期排名跃迁时用 chart.slope 或 chart.bump。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.line", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 多系列趋势折线图（chart.line · 行内直标 + 目标参考线）",
        "keywords": {
            "折线": 8, "趋势": 7, "月度走势": 8, "连续变化": 8, "波动": 7, "增长曲线": 8,
            "同比曲线": 7, "line": 7, "line chart": 11, "line graph": 11, "走势": 7,
        },
        "data_shapes": ("time_series", "trend"),
        "variants": "推荐 legend_position='direct'（末端行内直标消除来回扫图例）、reference_lines（target/average/linear_trend）与 formulas。",
        "visual_encoding": "连续斜率直觉传达增速拐点、周期性与背离。",
        "anti_pattern": "仅有 2 个时间点改用 chart.slope；强调整体与分项构成演化改用 chart.stacked-column-bar 或 chart.area。",
    },
    {
        "target": "ui.ft_chart", "ft_asset": "chart.boxplot", "kind": "ft_chart", "family": "quant_compare",
        "label": "FT 箱线分布图（chart.boxplot · 中位数/四分位/离群波动）",
        "keywords": {
            "分布": 8, "离散": 8, "箱线": 9, "中位数": 8, "分位": 8, "方差": 7, "稳定性": 7,
            "耗时分布": 8, "极值": 7, "boxplot": 9, "histogram": 7,
            "均值陷阱": 9, "偏态": 8, "长尾": 8, "p95": 8, "p90": 8, "四分位": 8, "回归均值": 7,
        },
        "data_shapes": ("distribution", "spread"),
        "variants": "并排展示多组数据的中位数、IQR 四分位箱与极值须线（单组频率分布可选 chart.histogram 或 chart.dot-plot）。",
        "visual_encoding": "揭露“均值看起来没问题、但长尾极值已爆表”的真实分布真相。",
        "anti_pattern": "只需要看单一均值汇总时用 chart.lollipop / chart.bar。",
    },
    {
        "target": "ui.kpi_strip", "kind": "ui_block", "family": "argument_governance",
        "label": "可视化 KPI 指标卡（1–6 卡 · 图标 + sparkline 走势 + progress 进度条）",
        "keywords": {
            "核心指标": 8, "总览数字": 8, "kpi": 8, "大字指标": 8, "快照": 7, "三个数": 7,
            "关键结果": 6, "达成概览": 6,
        },
        "data_shapes": ("kpi_snapshot",),
        "variants": "1–5 卡单行、6 卡自动 3×2 网格；每卡强烈建议配 semantic icon + sparkline 迷你走势或 progress/target_mark 进度条，拒绝纯文字卡片！",
        "visual_encoding": "大号数字 + 方向性 delta + 迷你图形，1 秒传递核心盘面健康度。",
        "anti_pattern": "指标彼此构成 100% 整体时用 ui.composition_bar；指标间是加减演进用 ui.budget_bridge。",
    },
    {
        "target": "ui.evidence_table", "kind": "ui_block", "family": "argument_governance",
        "label": "原生证据/核算表（精确论据、逐项摊算与多维对照一等载体）",
        "keywords": {
            "明细": 9, "台账": 8, "清单": 7, "单价": 9, "人天": 8, "核算表": 11, "核算": 8, "对照表": 9,
            "对比表": 10, "前后对比表": 11, "费用对比": 10, "费用明细": 11, "摊算": 11, "测算": 9,
            "拆算": 11, "拆账": 11, "算账": 10, "年费": 9, "节省金额": 10, "差额核算": 11, "差额": 7,
            "席位": 8, "报价": 9, "报价单": 10, "账单": 9, "预算表": 10, "财务测算": 11, "成本测算": 11,
            "口径核对": 10, "数据明细": 10, "按部门分摊": 10, "工作盘点": 8, "三类工作": 8, "任务清单": 8,
            "清单盘点": 8, "明细汇总": 9, "逐行核对": 9, "table": 7, "excel": 10,
        },
        "data_shapes": ("lookup_table", "accounting", "comparison_table"),
        "variants": "精确论据、逐项摊算与多维核对的一等载体；推荐搭配顶部 ui.kpi_strip（锚定 3–4 个核心结论数）+ 原生 evidence_table（右对齐数字、高亮合计/异常行、右侧 notes 结论条），或与 ui.budget_bridge 瀑布图同页互补。",
        "visual_encoding": "按行定位 + 按列对齐 + 数值可复算 + 轻斑马纹与焦点行高亮，扫描效率远胜强行包装的拓扑框。",
        "anti_pattern": "严禁往单元格里塞大段散文；多事项高层拍板/资源请示请改用 ui.decision_ask 分级；纯看趋势/分布/增减桥/流向时优先配图表（如 chart.waterfall / chart.sankey / chart.histogram）。",
    },
    {
        "target": "ui.card_grid", "kind": "ui_block", "family": "comparison_matrix",
        "label": "并列图标卡片网格（2–6 张纯色扁平原生卡片 · 内置语义图标 · 14pt 正文）",
        "keywords": {
            "四大文化": 12, "三大主题": 11, "核心文化": 10, "文化解读": 10, "主题解读": 10,
            "活动解读": 10, "核心理念": 10, "核心维度": 9, "四个方面": 9, "三个维度": 9,
            "核心内涵": 10, "并列要点": 9, "原则清单": 9, "核心主题": 9, "三问": 9,
            "card_grid": 12, "卡片网格": 11, "parallel pillars": 10, "key pillars": 10,
        },
        "data_shapes": ("parallel_concepts", "pillars", "cards"),
        "variants": "2–6 张原生纯色卡片（2–4 列自适应），内置 82 枚语义矢量图标、badge、14pt 正文与 highlight/tone 双兼容焦点高亮，零手画 SVG。",
        "visual_encoding": "干净纯色圆角卡 + 顶栏语义色条 + 内置矢量图标，仅高亮 1 张聚焦卡，其余保持中性灰白。",
        "anti_pattern": "存在严格先后步骤用 ui.step_sequence；进度风险跟踪用 ui.status_track；精细多维评分横评用 ui.dimension_compare；纯数字摊算/多列费用对照严禁用卡片堆砌，改用 ui.kpi_strip + ui.evidence_table 或 ui.budget_bridge。",
    },
]

# Dynamic routing keywords covering the remaining 58 FT Visual Vocabulary charts (10 flagship + 58 extra = ALL 68/68 FT charts).
FT_EXTRA_CHART_KEYWORDS: dict[str, dict] = {
    "chart.diverging-stacked-bar": {"kw": {"李克特": 12, "五级": 9, "满意度堆叠": 11, "正负堆叠": 11, "赞成反对": 9, "调研态度": 9, "diverging-stacked": 12}, "shapes": ("deviation", "likert")},
    "chart.spine": {"kw": {"脊柱图": 12, "正反对比": 10, "背靠背": 10, "男女对比": 8, "对称条形": 10, "spine": 11}, "shapes": ("deviation",)},
    "chart.surplus-deficit-filled-line": {"kw": {"盈余": 10, "赤字": 10, "盈亏填充": 12, "超预算线": 9, "正负面积": 10, "surplus": 11}, "shapes": ("deviation", "time_series")},
    "chart.column-line": {"kw": {"双轴": 12, "柱线": 12, "柱折": 12, "销量与增速": 11, "规模与增速": 11, "额与率": 10, "组合图": 9, "column-line": 12}, "shapes": ("correlation", "time_series")},
    "chart.connected-scatterplot": {"kw": {"轨迹散点": 12, "连线散点": 12, "时间轨迹": 10, "演变路径": 9, "connected-scatterplot": 12}, "shapes": ("correlation", "time_series")},
    "chart.bubble": {"kw": {"气泡图": 12, "三变量": 12, "三个变量": 12, "气泡": 10, "三维散点": 11, "规模气泡": 10, "bubble": 12}, "shapes": ("correlation", "3d_bubble")},
    "chart.xy-heatmap": {"kw": {"二维热力": 12, "相关热力": 12, "热力图": 10, "热力矩阵": 10, "色阶矩阵": 10, "heatmap": 11}, "shapes": ("correlation", "matrix")},
    "chart.ordered-bar": {"kw": {"降序条形": 11, "横向排行": 10, "条形排行": 10, "ordered-bar": 12, "权重排序": 11, "分值排行": 11, "评分高低": 10, "得分排名": 11, "百分制权重": 12, "权重对比": 10, "高低排序": 10}, "shapes": ("ranking",)},
    "chart.ordered-column": {"kw": {"降序柱状": 11, "柱状排行": 10, "竖向排行": 10, "ordered-column": 12}, "shapes": ("ranking",)},
    "chart.ordered-proportional-symbol": {"kw": {"排序气泡": 11, "比例气泡排行": 12, "排序面积圆": 10, "ordered-proportional": 12}, "shapes": ("ranking",)},
    "chart.dot-strip-plot": {"kw": {"点带": 12, "点带分布": 12, "个体排行": 9, "dot-strip": 12}, "shapes": ("ranking", "distribution")},
    "chart.bump": {"kw": {"凹凸图": 13, "凹凸": 12, "名次变化": 12, "排名变化": 12, "跨期排名": 12, "位次变化": 11, "排名演进": 11, "bump": 13}, "shapes": ("ranking", "time_series")},
    "chart.histogram": {"kw": {
        "直方图": 12, "频数分布": 11, "区间频次": 10, "柱状分布": 9, "histogram": 12,
        "概率分布": 12, "偏态": 11, "重尾": 11, "长尾分布": 11, "密度曲线": 11, "分箱": 10,
        "人数分布": 10, "消耗分布": 10, "分布图": 9, "分布形态": 9, "均值上限": 9,
    }, "shapes": ("distribution",)},
    "chart.dot-plot": {"kw": {"范围点图": 12, "区间点图": 12, "最高最低": 10, "哑铃图": 11, "区间差": 9, "dot-plot": 12}, "shapes": ("distribution", "ranges")},
    "chart.barcode-plot": {"kw": {"条码图": 12, "条码密度": 12, "一维密度": 10, "barcode": 12}, "shapes": ("distribution",)},
    "chart.violin-plot": {"kw": {"小提琴": 13, "核密度": 12, "双峰分布": 10, "概率密度": 10, "violin plot": 13, "violin chart": 13, "violin-plot": 13}, "shapes": ("distribution",)},
    "chart.population-pyramid": {"kw": {"人口金字塔": 13, "年龄结构": 11, "男女年龄": 11, "双向金字塔": 12, "年龄分布": 10, "population-pyramid": 13}, "shapes": ("distribution",)},
    "chart.cumulative-curve": {"kw": {"累计分布": 12, "ecdf": 13, "累积曲线": 11, "分位曲线": 10, "cumulative": 11}, "shapes": ("distribution",)},
    "chart.frequency-polygons": {"kw": {"频数多边形": 13, "折线分布": 10, "多组频数": 10, "frequency-polygons": 13}, "shapes": ("distribution",)},
    "chart.beeswarm": {"kw": {"蜂群图": 13, "蜂群": 12, "无重叠散点": 11, "个体分布": 9, "beeswarm": 13}, "shapes": ("distribution",)},
    "chart.column": {"kw": {"竖柱图": 9, "柱状图": 8, "年度对比柱": 9, "单系列柱": 9, "column": 8}, "shapes": ("magnitude", "time_series")},
    "chart.area": {"kw": {"面积图": 11, "面积趋势": 11, "累计面积": 10, "area chart": 12, "area graph": 12, "stacked area": 12}, "shapes": ("time_series",)},
    "chart.candlestick": {"kw": {"k线": 13, "蜡烛图": 13, "开高低收": 12, "价格波动": 10, "ohlc": 12, "candlestick": 13}, "shapes": ("time_series", "ranges")},
    "chart.fan-chart": {"kw": {"扇形图": 12, "预测区间": 12, "置信区间": 12, "不确定性预测": 11, "上下界预测": 11, "fan-chart": 13}, "shapes": ("time_series", "forecast")},
    "chart.calendar-heatmap": {"kw": {"日历热力": 13, "每日活跃": 11, "全年每日": 11, "打卡热力": 11, "日度热力": 11, "calendar-heatmap": 13}, "shapes": ("time_series", "matrix")},
    "chart.priestley-timeline": {"kw": {"水平跨度时间带": 12, "生命周期跨度": 10, "存续区间": 10, "priestley": 13}, "shapes": ("time_series", "timeline")},
    "chart.circle-timeline": {"kw": {"气泡时间轴": 13, "事件体量时间": 12, "时间气泡": 11, "circle-timeline": 13}, "shapes": ("time_series", "timeline")},
    "chart.vertical-timeline": {"kw": {"纵向时间轴": 11, "竖向历史轴": 11, "vertical-timeline": 12}, "shapes": ("time_series", "timeline")},
    "chart.seismogram": {"kw": {"脉冲图": 12, "振幅图": 12, "地震波": 12, "突发峰值": 10, "seismogram": 13}, "shapes": ("time_series",)},
    "chart.streamgraph": {"kw": {"河流图": 13, "主题河流": 13, "流图": 10, "品类演变流": 11, "streamgraph": 13}, "shapes": ("time_series",)},
    "chart.bar": {"kw": {"条形图": 8, "横向对比": 8, "横条": 8, "bar": 7, "bar chart": 11, "bar graph": 11}, "shapes": ("magnitude",)},
    "chart.paired-column": {"kw": {"分组柱": 11, "并列柱": 11, "双柱对比": 11, "计划与实际柱": 10, "paired-column": 12}, "shapes": ("magnitude",)},
    "chart.paired-bar": {"kw": {"分组条": 11, "并列条": 11, "双条对比": 11, "paired-bar": 12}, "shapes": ("magnitude",)},
    "chart.proportional-symbol": {"kw": {"比例面积圆": 12, "面积圆": 11, "圆面积对比": 11, "proportional-symbol": 12}, "shapes": ("magnitude",)},
    "chart.isotype": {"kw": {"象形图": 13, "人形图标": 12, "人像计数": 11, "isotype": 13}, "shapes": ("magnitude",)},
    "chart.radar": {"kw": {"雷达图": 13, "蛛网图": 13, "六维": 11, "五维": 10, "多维能力": 12, "能力雷达": 13, "综合评分": 9, "radar": 13, "多维评分": 11, "综合能力对比": 11, "均衡性对比": 10}, "shapes": ("magnitude", "radar")},
    "chart.parallel-coordinates": {"kw": {"平行坐标": 13, "多维参数": 11, "高维特征": 11, "parallel-coordinates": 13}, "shapes": ("magnitude",)},
    "chart.grouped-symbol": {"kw": {"点阵图": 12, "分组点阵": 12, "单位计数": 10, "grouped-symbol": 12}, "shapes": ("magnitude",)},
    "chart.pie": {"kw": {"饼图": 10, "饼状图": 10, "简单占比": 8, "pie": 10, "pie chart": 12, "pie graph": 12}, "shapes": ("part_to_whole",)},
    "chart.doughnut": {"kw": {"环形图": 11, "甜甜圈": 11, "空心环": 10, "doughnut": 11, "donut": 11}, "shapes": ("part_to_whole",)},
    "chart.treemap": {"kw": {"矩形树图": 13, "树图": 11, "层级占比": 12, "面积树": 11, "treemap": 13}, "shapes": ("part_to_whole", "hierarchy")},
    "chart.voronoi": {"kw": {"泰森多边形": 13, "不规则面积占比": 11, "voronoi": 13}, "shapes": ("part_to_whole",)},
    "chart.arc": {"kw": {"议席图": 13, "席位分布": 12, "半圆占比": 12, "arc": 11}, "shapes": ("part_to_whole",)},
    "chart.gridplot": {"kw": {"华夫图": 13, "百格图": 13, "方格占比": 12, "waffle": 13, "gridplot": 13}, "shapes": ("part_to_whole",)},
    "chart.venn": {"kw": {"精确计数维恩": 12, "数值集合交集": 11, "定量维恩": 11}, "shapes": ("part_to_whole", "sets")},
    "chart.waterfall": {"kw": {"ft瀑布": 11, "纯数据瀑布": 10}, "shapes": ("part_to_whole", "flow")},
    "chart.proportional-stacked-bar": {"kw": {"100%堆叠": 12, "百分比堆叠": 12, "结构占比对比": 11, "归一堆叠": 11, "proportional-stacked": 12}, "shapes": ("part_to_whole",)},
    "chart.sunburst": {"kw": {"旭日图": 13, "多层环形": 12, "层级圆环": 11, "sunburst": 13}, "shapes": ("part_to_whole", "hierarchy")},
    "chart.choropleth": {"kw": {"分级填色地图": 14, "填色地图": 13, "地理分布": 12, "各省": 11, "省份": 11, "区域地图": 12, "地图": 10, "全国分布": 11, "choropleth": 14}, "shapes": ("spatial", "map")},
    "chart.map-proportional-symbol": {"kw": {"地理气泡": 13, "城市气泡": 12, "地图气泡": 13, "网点体量地图": 12}, "shapes": ("spatial", "map")},
    "chart.flow-map": {"kw": {"迁徙图": 13, "流向地图": 13, "地理流向": 13, "航线图": 12, "物流流向": 11, "flow-map": 13}, "shapes": ("spatial", "flow")},
    "chart.contour-map": {"kw": {"等值线": 13, "等高线": 13, "空间密度场": 11, "contour": 13}, "shapes": ("spatial",)},
    "chart.equalised-cartogram": {"kw": {"方块地图": 13, "瓷砖地图": 13, "等面积地图": 13, "cartogram": 12}, "shapes": ("spatial", "map")},
    "chart.scaled-cartogram": {"kw": {"缩放地图": 13, "变形地理图": 13, "体量变形地图": 12}, "shapes": ("spatial", "map")},
    "chart.dot-density": {"kw": {"点密度地图": 13, "网点散点地图": 12, "地理事件点": 11, "dot-density": 13}, "shapes": ("spatial", "map")},
    "chart.map-heatmap": {"kw": {"地理热力": 13, "空间热力": 13, "区域热力图": 12, "map-heatmap": 13}, "shapes": ("spatial", "map")},
    "chart.chord": {"kw": {"和弦图": 13, "和弦": 12, "双向流向": 12, "互相流动": 11, "跨区互转": 11, "chord": 13}, "shapes": ("flow", "graph")},
    "chart.network": {"kw": {"关系网络": 12, "网络拓扑图": 12, "权重网络": 12, "节点关联": 11, "图谱": 10, "供应链网络": 11, "network": 12}, "shapes": ("flow", "graph")},
}

# Structural & layout page template rules (ALL 19/19 active templates via ui.template_design)
TEMPLATE_ROUTING_RULES: list[dict] = [
    {
        "target": "ui.template_design", "template_id": "design.cover/split", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 分栏封面（design.cover/split）",
        "keywords": {"封面": 14, "首页": 10, "开场封面": 13, "cover": 12, "cover/split": 14},
        "data_shapes": ("cover",),
        "variants": "经典左右分栏封面（subtitle 为 36pt 主视觉大标题，title 为 18pt 眉标）；绑定企业 Theme Pack 时自动继承封面底色。",
        "visual_encoding": "清晰区分汇报主题、副标题与汇报人/部门/日期元数据。",
        "anti_pattern": "仅用于汇报首屏封面，不用于正文论证页。",
    },
    {
        "target": "ui.template_design", "template_id": "design.cover/arrow", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 方向箭头封面（design.cover/arrow）",
        "keywords": {"方向封面": 14, "箭头封面": 14, "推进封面": 11, "cover/arrow": 14},
        "data_shapes": ("cover_arrow",),
        "variants": "带右侧大箭头方向标识的封面变式，适合变革/转型/年度推进汇报首屏。",
        "visual_encoding": "横向箭头强化推进方向感与行动导向。",
        "anti_pattern": "仅用于汇报首屏封面，不用于正文论证页。",
    },
    {
        "target": "ui.template_design", "template_id": "design.toc/grid6", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 六格目录（design.toc/grid6）",
        "keywords": {"目录": 14, "议程": 12, "章节导览": 12, "大纲页": 11, "toc": 12, "agenda": 11, "六章目录": 14, "toc/grid6": 14},
        "data_shapes": ("toc",),
        "variants": "适合 5–6 章长汇报的网格式目录导览，每项支持语义图标自动映射。",
        "visual_encoding": "编号网格一眼确立全篇章节结构。",
        "anti_pattern": "≤6 页短汇报无需目录页；3–4 章改用 design.toc/list4。",
    },
    {
        "target": "ui.template_design", "template_id": "design.toc/list4", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 四项列表目录（design.toc/list4）",
        "keywords": {"四章目录": 14, "三章目录": 14, "精简目录": 13, "列表目录": 13, "toc/list4": 14},
        "data_shapes": ("toc_short",),
        "variants": "适合 3–4 章汇报的纵向条带目录，左标题右导读更清爽。",
        "visual_encoding": "纵向编排让 3–4 个核心章节各自保有充分导读空间。",
        "anti_pattern": "5–6 章改用 design.toc/grid6；短汇报直接结论开篇。",
    },
    {
        "target": "ui.template_design", "template_id": "design.chapter/number", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 大号章节过渡页（design.chapter/number）",
        "keywords": {"章节页": 14, "过渡页": 13, "分节页": 13, "chapter": 12, "chapter/number": 14},
        "data_shapes": ("chapter",),
        "variants": "左大号章节数字 + 右承上启下说明，适合长汇报正文大章切换。",
        "visual_encoding": "大号章节号瞬间建立节奏停顿与主题切换。",
        "anti_pattern": "仅在 10 页以上长汇报大章节切换时使用；Backup 分隔改用 design.chapter/band。",
    },
    {
        "target": "ui.template_design", "template_id": "design.chapter/band", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 横带分节/Backup 分隔页（design.chapter/band）",
        "keywords": {"横带过渡": 14, "备查分隔": 14, "backup分隔": 14, "附录分隔": 13, "备查页分隔": 14, "chapter/band": 14},
        "data_shapes": ("divider", "backup_divider"),
        "variants": "上主题横带 + 下说明文，专用于正片结束后的 Backup 备查组分隔或简洁章节过场。",
        "visual_encoding": "高对比色条干净切分正片与 Backup 备查边界。",
        "anti_pattern": "正文小节无需频繁插入分隔页。",
    },
    {
        "target": "ui.template_design", "template_id": "design.kpi/strip-4", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 四项指标横条概览（design.kpi/strip-4）",
        "keywords": {"四指标横条": 14, "四项指标概览": 13, "四个核心数": 12, "kpi横条": 12, "kpi/strip-4": 14},
        "data_shapes": ("kpi_4",),
        "variants": "4 项核心指标横向单排 + 底部汇总判断句，适合季度/年度 4 指标速览。",
        "visual_encoding": "等宽 4 列大数字 + 统一底总结句，1 秒扫清核心盘面。",
        "anti_pattern": "指标 ≥5 个或需要 sparkline/进度条时改用弹性 ui.kpi_strip。",
    },
    {
        "target": "ui.template_design", "template_id": "design.kpi/cards-3", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 三指标大卡概览（design.kpi/cards-3）",
        "keywords": {"三指标卡": 14, "三张指标卡": 14, "三大核心数": 12, "kpi/cards-3": 14},
        "data_shapes": ("kpi_3",),
        "variants": "3 张大号 KPI 主卡 + 底部汇总判断句，留白舒展适合高管首屏定调。",
        "visual_encoding": "三张大卡聚焦 3 个最关键经营指标，避免数字泛滥。",
        "anti_pattern": "需要 4–6 指标或趋势微图时改用 ui.kpi_strip。",
    },
    {
        "target": "ui.template_design", "template_id": "design.parallel/columns-2", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 双栏并列概览（design.parallel/columns-2）",
        "keywords": {"两列并列": 14, "双栏并列": 13, "两项并列": 12, "左右两块": 11, "parallel/columns-2": 14},
        "data_shapes": ("parallel_2",),
        "variants": "2 列等宽带顶线卡片，适合两大核心抓手、双轮驱动或两板块并行说明。",
        "visual_encoding": "左右双栏清晰隔离两条并行主线，避免挤成单段文字墙。",
        "anti_pattern": "需要假设对比与反方拆驳时改用 ui.as_is_to_be；有因果分岔用 ui.fork_paths。",
    },
    {
        "target": "ui.template_design", "template_id": "design.parallel/columns-3", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 三列并列概览（design.parallel/columns-3）",
        "keywords": {"三列并列": 14, "三项并列": 13, "三栏概览": 13, "三项重点": 12, "三大任务": 11, "三驾马车": 11, "parallel/columns-3": 14},
        "data_shapes": ("parallel_3",),
        "variants": "3 列带图标与顶色线并列卡片，适合三项独立并列方案/重点举措总览（无屋顶/地基依赖关系时替代房型图）。",
        "visual_encoding": "三栏平行展开，天然区分三项平级重点而不强行套战略屋隐喻。",
        "anti_pattern": "存在顶层统一目标+共享底座时用 ui.house_pillars；条目 ≥4 时改用 grid-4 或弹性积木。",
    },
    {
        "target": "ui.template_design", "template_id": "design.parallel/rows-3", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 三行横带并列（design.parallel/rows-3）",
        "keywords": {"三行并列": 14, "三条横带": 13, "三行要点": 12, "横排三项": 12, "parallel/rows-3": 14},
        "data_shapes": ("parallel_rows_3",),
        "variants": "3 条左标题块+右展开说明的横向条带，适合文字略丰、强调逐条横向阅读的 3 项举措。",
        "visual_encoding": "左标签底纹锁主题、右宽栏展细则，比三竖列更适合长句中文要点。",
        "anti_pattern": "有严格上下层级调用关系时改用 ui.architecture_frame。",
    },
    {
        "target": "ui.template_design", "template_id": "design.parallel/grid-4", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 2×2 四宫格并列（design.parallel/grid-4）",
        "keywords": {"四宫格": 14, "四块并列": 13, "2x2并列": 13, "四大板块": 12, "四项举措": 11, "parallel/grid-4": 14},
        "data_shapes": ("parallel_4",),
        "variants": "2×2 四格并列卡片（支持 icon），适合四大板块/四项重点任务概览。",
        "visual_encoding": "四格均衡排布避免四竖列过窄断行。",
        "anti_pattern": "存在二维连续坐标时用 ui.quadrant_matrix；条目 ≥5 时改用 ui.mind_map 或 ui.house_pillars。",
    },
    {
        "target": "ui.template_design", "template_id": "design.comparison/pairs-2", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 双组同基准对比（design.comparison/pairs-2）",
        "keywords": {"两组对照": 14, "双组对比": 13, "正反两项": 12, "前后两组": 12, "comparison/pairs-2": 14},
        "data_shapes": ("compare_pairs_2",),
        "variants": "左右双表头 + 2 组同行基准对比，适合简明的 A/B 或新旧两条核心差异对照。",
        "visual_encoding": "同行强对齐直出差异，比纯文字描述快 3 倍。",
        "anti_pattern": "超过 2 个对象或需 5 点评分时用 ui.dimension_compare；有反方质疑辩论用 ui.as_is_to_be。",
    },
    {
        "target": "ui.template_design", "template_id": "design.comparison/pairs-3", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 三组同基准对比（design.comparison/pairs-3）",
        "keywords": {"三组对照": 14, "三项逐条对比": 14, "三组对比": 13, "同基准三组": 13, "comparison/pairs-3": 14},
        "data_shapes": ("compare_pairs_3",),
        "variants": "左右双栏 + 3 组逐条同口径对比，适合旧机制 vs 新机制 3 维度清晰对照。",
        "visual_encoding": "三组并行逐条比对，直观暴露制度或方案切换带来的三处关键变化。",
        "anti_pattern": "≥3 个方案多维横向打分改用 ui.dimension_compare。",
    },
    {
        "target": "ui.template_design", "template_id": "design.matrix/grid-4x3", "kind": "template_design", "family": "structural_page",
        "label": "版式模板 · 4×3 标准查询矩阵（design.matrix/grid-4x3）",
        "keywords": {"4x3查询矩阵": 14, "查询矩阵": 13, "四行三列矩阵": 13, "对照查询表": 11, "matrix/grid-4x3": 14},
        "data_shapes": ("matrix_4x3",),
        "variants": "固定 4 行 × 3 列结构化网格，适合规章速查、四类场景 × 三项口径对照。",
        "visual_encoding": "行头+列头正交交叉，一眼查到对应格规则。",
        "anti_pattern": "需要任意 M×N 网格或语义状态胶囊时改用 ui.value_matrix 或 ui.relationship_matrix。",
    },
    {
        "target": "ui.template_design", "template_id": "design.image/hero-right", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 单图右置图文页（design.image/hero-right）",
        "keywords": {"截图说明": 12, "照片展示": 12, "实景图": 12, "图文页": 12, "产品图": 11, "image/hero-right": 14},
        "data_shapes": ("image",),
        "variants": "左侧精炼要点 + 右侧单张大图；带右侧结构化编号批注也可用 ui.annotated_figure。",
        "visual_encoding": "真实截图/照片占视觉大头，文字只讲图中看不出的判断。",
        "anti_pattern": "无真实图片素材时严禁空占位，改用逻辑拓扑或手画 ui.custom_svg；3 张图改用 design.image/gallery-3。",
    },
    {
        "target": "ui.template_design", "template_id": "design.image/gallery-3", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 三图并列画廊（design.image/gallery-3）",
        "keywords": {"三图画廊": 14, "三张现场图": 14, "多图对比展示": 13, "三张照片": 13, "image/gallery-3": 14},
        "data_shapes": ("image_gallery",),
        "variants": "3 张实景图/产品截图横向等宽并排 + 图下短标题与说明。",
        "visual_encoding": "三图同屏横向对比，直观展示多现场/多阶段实物变化。",
        "anti_pattern": "无真实图片素材时严禁空占位。",
    },
    {
        "target": "ui.template_design", "template_id": "design.ending/thanks", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 简洁致谢封底（design.ending/thanks）",
        "keywords": {"结束页": 14, "致谢": 14, "封底": 14, "ending slide": 13, "closing slide": 13, "thank you slide": 14, "ending/thanks": 14},
        "data_shapes": ("ending",),
        "variants": "纯致谢封底，绑定企业 Theme Pack 时自动继承企业 Closing 视觉。",
        "visual_encoding": "简洁封底，不堆砌废话。",
        "anti_pattern": "高层例会通常直接以 ui.decision_ask 或 design.ending/actions 行动收口。",
    },
    {
        "target": "ui.template_design", "template_id": "design.ending/actions", "kind": "template_design", "family": "structural_page",
        "label": "结构页模板 · 行动清单收口页（design.ending/actions）",
        "keywords": {"行动收口": 14, "下一步行动页": 13, "责任人行动清单": 12, "ending/actions": 14},
        "data_shapes": ("ending_actions",),
        "variants": "收束总结 + 最多 4 条带责任人（owner）与日期（date）的落地行动清单。",
        "visual_encoding": "散会即执行的责任人+死线收口，杜绝空洞致谢。",
        "anti_pattern": "存在未决选项待高层拍板时优先用 ui.decision_ask。",
    },
]


EXECUTIVE_TEMPLATE_ROUTING_RULES: list[dict] = [
    {
        "target": "ui.template_design", "template_id": "design.split/chart-left-insight-right", "kind": "template_design", "family": "structural_page",
        "label": "高管正文模板 · 左图右结论 65/35 黄金双栏（design.split/chart-left-insight-right）",
        "keywords": {"左图右结论": 14, "左图右文": 13, "左图右洞察": 14, "图表配结论": 12, "chart-left-insight-right": 14},
        "data_shapes": ("chart_and_insight",),
        "variants": "左 64% 承载任意 FT 数据图，右 36% 承载大字结论锚点 + 1–3 条洞察卡，支持卡片皮肤。",
        "visual_encoding": "非对称黄金双栏兼顾硬数据证据与高管 10 秒核心结论扫读。",
        "anti_pattern": "纯定性文字无量化图表时改用 design.split/asymmetric-1-plus-3。",
    },
    {
        "target": "ui.template_design", "template_id": "design.split/asymmetric-1-plus-3", "kind": "template_design", "family": "structural_page",
        "label": "高管正文模板 · 左 1 锚点结论 + 右 3 支撑论据（design.split/asymmetric-1-plus-3）",
        "keywords": {"左一右三": 14, "1+3论证": 14, "金字塔论证页": 13, "左结论右论据": 13, "asymmetric-1-plus-3": 14},
        "data_shapes": ("pyramid_argument",),
        "variants": "左 35% 深色强调主论断与核心指标，右 65% 正交总线展开 2–4 条编号支撑论据。",
        "visual_encoding": "结论前置加编号论据的典型咨询金字塔单页骨架。",
        "anti_pattern": "需要展示复杂多层级树拆解时改用 ui.issue_tree。",
    },
    {
        "target": "ui.template_design", "template_id": "design.table/annotated-focus", "kind": "template_design", "family": "structural_page",
        "label": "高管正文模板 · 重点表格 + 右侧批注解读（design.table/annotated-focus）",
        "keywords": {"表格配批注": 14, "左表右批注": 14, "表格重点解读": 13, "带批注表格": 13, "annotated-focus": 14},
        "data_shapes": ("annotated_table",),
        "variants": "左 63% 原生可编辑 PowerPoint 表格（支持 8 种表皮肤），右 35% 1–3 条重点行解读批注卡。",
        "visual_encoding": "告别干巴巴整页纯表格，直接帮听众标出该看哪两行与为什么。",
        "anti_pattern": "列数超过 7 列的超宽财务台账应独占整页用 ui.evidence_table (full_grid_white)。",
    },
    {
        "target": "ui.template_design", "template_id": "design.summary/exec-one-pager", "kind": "template_design", "family": "structural_page",
        "label": "高管正文模板 · 高管一页纸决策摘要（design.summary/exec-one-pager）",
        "keywords": {"一页纸摘要": 14, "高管一页纸": 14, "一页纸决策": 14, "exec-one-pager": 14, "one-pager": 13},
        "data_shapes": ("executive_one_pager",),
        "variants": "顶 2–4 KPI 摘要 + 左方案盘面要点 + 右焦点拍板事项与风险边界。",
        "visual_encoding": "一页内完成立项或高管例会的背景、方案、风险与拍板收口。",
        "anti_pattern": "严控总字数 ≤200 字，切忌把整份周报硬塞进一页。",
    },
    {
        "target": "ui.template_design", "template_id": "design.case/before-after-metric", "kind": "template_design", "family": "structural_page",
        "label": "高管正文模板 · 改造前后对比 + 量化收益 Δ 条（design.case/before-after-metric）",
        "keywords": {"改造前后对比": 14, "前后对比量化收益": 14, "优化成效对比": 13, "before-after-metric": 14, "改造收益页": 13},
        "data_shapes": ("before_after_impact",),
        "variants": "左上改造前痛点 → 右上改造后方案 + 底部 2–4 枚醒目 Δ 量化收益徽章条。",
        "visual_encoding": "极强反差对比 + 底部大号量化 Δ 数字，最适合结项复盘与 ROI 验收。",
        "anti_pattern": "缺少可验证改造前后实测收益时改用 ui.as_is_to_be 标明假设前提。",
    },
    {
        "target": "ui.template_design", "template_id": "design.timeline/roadmap-banded", "kind": "template_design", "family": "structural_page",
        "label": "高管正文模板 · 分轨季度路线图整页模板（design.timeline/roadmap-banded）",
        "keywords": {"分轨路线图": 14, "季度分轨路线图": 14, "多轨季度规划": 13, "roadmap-banded": 14},
        "data_shapes": ("banded_roadmap",),
        "variants": "顶部 3–6 周期标尺 + 当前期高亮带 + 2–4 条工作流轨道条 + 底部风险卡点提示栏。",
        "visual_encoding": "比纯文字排期直观展示跨团队季度协同节奏与当前推进窗口。",
        "anti_pattern": "超过 10 个精细任务且含精确日历起止日期改用 ui.gantt_roadmap。",
    },
]


def _all_routing_rules() -> list[dict]:
    """Combine curated topology/flagship FT rules + ALL remaining 58 FT charts + 19 classic + 6 executive templates."""
    rules = list(ROUTING_RULES) + list(TEMPLATE_ROUTING_RULES) + list(EXECUTIVE_TEMPLATE_ROUTING_RULES)
    existing_ft = {r.get("ft_asset") for r in ROUTING_RULES if r.get("ft_asset")}
    from presentation_chart_assets import chart_assets
    for c in chart_assets():
        cid = c["id"]
        if cid in existing_ft:
            continue
        extra = FT_EXTRA_CHART_KEYWORDS.get(cid, {})
        kw = dict(extra.get("kw") or {})
        # Always include label_cn, English label, and bare slug as searchable signals
        lbl_cn = c.get("label_cn") or c["label"]
        kw.setdefault(lbl_cn.split("（")[0].strip(), 11)
        kw.setdefault(cid.removeprefix("chart."), 11)
        cats_cn = " / ".join(c.get("categories_cn") or c.get("categories") or [])
        rules.append({
            "target": "ui.ft_chart",
            "ft_asset": cid,
            "kind": "ft_chart",
            "family": "quant_compare",
            "label": f"FT {lbl_cn}（{cid} · {cats_cn}）",
            "keywords": kw,
            "data_shapes": tuple(extra.get("shapes") or c.get("categories") or ()),
            "variants": f"全量 FT {cid}（family={c['family']}），原生支持 think-cell 图例位置（legend_position）、数据标识（show_values/label_content）、重点分类高亮（highlight_categories）、差异/CAGR/括弧、参考线与公式条；在 split/stack 中自动自适应槽宽与高度。",
            "visual_encoding": f"以 FT {cats_cn} 编码直接呈现量化分布/关系（见 discover --charts --query {cid.removeprefix('chart.')} 获取精确 data schema）。",
            "anti_pattern": "若无真实定量数值支撑，不要编造数据套图，改用对应逻辑拓扑。",
        })
    return rules


_DIM_RE = re.compile(r"(\d+)\s*[列阶期步]\s*[×xX*]?\s*(\d+)\s*[行道层组]?")
_MAT_RE = re.compile(r"(\d+)\s*[×xX*]\s*(\d+)")
_STEPS_RE = re.compile(r"(\d+)\s*(?:个)?(?:步骤|步|阶段|环节)")
_PARALLEL_RE = re.compile(r"(\d+)\s*(?:列|个并列|项并列|个维度|张指标|个指标|项对比)")
_COMBO_CUES = (
    "左图", "右图", "左侧", "右侧", "左边", "右边", "既要", "又要", "同时展示", "同时呈现",
    "一方面", "另一方面", "搭配", "配合", "组合", "上总下分", "左总右分", "全局", "局部",
    "总览+", "上方", "下方", "加一个", "配一个", "再配", "并置",
)
_CONTEXT_ANCHORS = {
    "ui.composition_bar", "ui.status_track", "ui.interval_timeline",
    "ui.decision_tree", "ui.kpi_strip", "ui.evidence_table",
}


def _detect_dimensions_and_variants(intent: str) -> dict:
    """Detect explicit grid/step/lane dimensions from intent so the engine recommends elastic variants instead of truncation."""
    text = str(intent or "")
    hints: list[str] = []
    detected: dict = {}

    m_sw = _DIM_RE.search(text)
    if m_sw:
        c, r = int(m_sw.group(1)), int(m_sw.group(2))
        detected["cols"], detected["rows"] = c, r
        if any(k in text for k in ("泳道", "跨部门", "交接", "流转", "swimlane")):
            if c <= 8 and r <= 7:
                orient = "vertical" if (r <= 3 and c >= 6 and c >= r + 3) else "horizontal"
                hints.append(
                    f"检测到 {c} 列(阶段) × {r} 行(泳道)：`ui.swimlane_flow` 原生支持 2..8 阶段 × 2..7 泳道，请直接按 {c}×{r} 完整绘制（orientation='{orient}'），严禁擅自简化成 3×3！"
                )
            else:
                hints.append(
                    f"检测到 {c}×{r} 超密泳道（超过单页 9pt 可读物理极限 8×7）：请拆分为 2 页（第 1 页总览 + 第 2 页关键阶段展开）或用 `ui.custom_svg` 分区，严禁静默删减行/列！"
                )

    m_mat = _MAT_RE.search(text)
    if m_mat and "cols" not in detected:
        a, b = int(m_mat.group(1)), int(m_mat.group(2))
        detected["grid_rows"], detected["grid_cols"] = a, b
        if any(k in text for k in ("矩阵", "热力", "九宫", "格", "matrix", "swot")):
            if 2 <= a <= 5 and 2 <= b <= 5:
                hints.append(f"检测到 {a}×{b} 离散矩阵：`ui.value_matrix` 原生支持 2..5 行 × 2..5 列任意网格，请直接按 {a}×{b} 绘制。")
            else:
                hints.append(f"检测到 {a}×{b} 超大矩阵：请用 `ui.ft_chart` (chart.xy-heatmap) 呈现高维热力密度，或拆页聚焦关键象限。")

    m_st = _STEPS_RE.search(text)
    if m_st and not ("cols" in detected and any(k in text for k in ("泳道", "swimlane"))):
        n = int(m_st.group(1))
        detected["step_count"] = n
        if 6 <= n <= 10:
            hints.append(f"检测到 {n} 个步骤/阶段：`ui.step_sequence`（variant='serpentine'）与 `ui.chevron_flow`（7–8 阶段自动双行）均原生支持，无需硬砍成 3–4 步。")
        elif n > 10:
            hints.append(f"检测到 {n} 步超长链路：建议按里程碑合并为 2 页分期步序图，并在每页顶部交代所处全局段。")

    m_par = _PARALLEL_RE.search(text)
    if m_par and "cols" not in detected:
        n = int(m_par.group(1))
        detected["item_count"] = n
        if n >= 5:
            hints.append(
                f"检测到 {n} 项并列/指标：固定模板 `design.parallel/columns-3`（上限 3）与 `grid-4`（上限 4）不适配此维数，请改用弹性 `ui.kpi_strip`（1–6 卡，6 卡自动 3×2）、`ui.house_pillars`（2–6 支柱）、`ui.mind_map`（3–8 枝）或 `split`+`stack` 组合，严禁强删条目迁就 3 列模板！"
            )

    return {"detected": detected, "variant_hints": hints}


def _detect_composition(intent: str, scored: list[tuple]) -> dict | None:
    """Detect when a slide intent calls for a 1-Focal + 1-Context multi-visual combination (`split` / `stack`)."""
    text = str(intent or "")
    has_cue = any(cue in text for cue in _COMBO_CUES)
    positive = [item for item in scored if item[1] >= 6.0]
    if len(positive) < 2:
        return None

    first = positive[0]
    # Find strongest complementary candidate from a different family (or different target if explicit cue)
    partner = None
    for cand in positive[1:]:
        same_target = (cand[2]["target"] == first[2]["target"] and cand[2].get("ft_asset") == first[2].get("ft_asset"))
        if same_target:
            continue
        diff_family = cand[2]["family"] != first[2]["family"]
        if diff_family and (has_cue or cand[1] >= 11.0):
            partner = cand
            break
        if has_cue and cand[1] >= 8.0 and cand[2]["target"] != first[2]["target"]:
            partner = cand
            break
    if partner is None:
        return None

    r1, r2 = first[2], partner[2]
    # Decide which is context (35% anchor) vs focal (65% main visual)
    if r1["target"] in _CONTEXT_ANCHORS and r2["target"] not in _CONTEXT_ANCHORS:
        context_r, focal_r = r1, r2
        context_left = True
    elif r2["target"] in _CONTEXT_ANCHORS and r1["target"] not in _CONTEXT_ANCHORS:
        focal_r, context_r = r1, r2
        context_left = ("左" in text and any(k in text for k in ("占比", "盘面", "全局", "总盘")))
    else:
        focal_r, context_r = r1, r2
        context_left = False

    def _brief_node(rule: dict, role: str, tag: str, bid: str) -> dict:
        skel = _starter_skeleton(rule)
        skel["id"] = bid
        skel["focus_role"] = role
        skel["focus_tag"] = tag
        return skel

    if context_r["target"] == "ui.kpi_strip":
        return {
            "mode": "kpi_header_plus_main",
            "rationale": "顶部 `ui.kpi_strip`（指标+sparkline/进度条）作全局锚，下方主区由主视觉承担论证；引擎自动分配剩余高度防溢出。",
            "top_context": context_r["target"],
            "main_focal": focal_r["target"] + (f" ({focal_r['ft_asset']})" if focal_r.get("ft_asset") else ""),
            "ready_blocks_skeleton": [
                _starter_skeleton(context_r),
                _starter_skeleton(focal_r),
            ],
        }

    ctx_node = _brief_node(context_r, "context", "全局锚点 / 边界约束", "ctx-vis")
    foc_node = _brief_node(focal_r, "focal", "主要矛盾 · 核心论证", "foc-vis")
    items = [ctx_node, foc_node] if context_left else [foc_node, ctx_node]
    ratios = [1, 1.85] if context_left else [1.85, 1]
    return {
        "mode": "asymmetric_split",
        "ratios": ratios,
        "focal": focal_r["target"] + (f" ({focal_r['ft_asset']})" if focal_r.get("ft_asset") else ""),
        "context": context_r["target"] + (f" ({context_r['ft_asset']})" if context_r.get("ft_asset") else ""),
        "rationale": "检测到双视觉组合诉求：按整体与局部/主次矛盾采用 65:35 非对称 `split`（如需在辅栏上下叠加 `kpi_strip` + `callout_banner`/图示，可直接嵌套 `block: 'stack'`，引擎自动传播槽宽与剩余高度防溢出）。",
        "ready_split_skeleton": {
            "id": "main-split",
            "block": "split",
            "ratios": ratios,
            "column_gap": 22,
            "items": items,
        },
    }


def _suggest_icons(intent: str, limit: int = 5) -> list[dict]:
    """Match up to `limit` verified semantic icons directly from the slide intent."""
    low = str(intent or "").casefold()
    scored = []
    for skey, meta in SEMANTIC_ICONS.items():
        score = 0
        matched_tags = []
        for tag in meta["tags"]:
            t = tag.casefold()
            if t in low:
                score += len(t) * 2 + (3 if len(t) >= 2 else 0)
                matched_tags.append(tag)
        if score > 0:
            scored.append((score, skey, meta["label_cn"], matched_tags[:3]))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [{"name": k, "label_cn": lbl, "matched": tags} for _, k, lbl, tags in scored[:limit]]


def _starter_skeleton(rule: dict) -> dict:
    target = rule["target"]
    if target == "ui.template_design" and rule.get("template_id"):
        from presentation_executive_templates import EXECUTIVE_PAGE_TEMPLATES
        tid = rule["template_id"]
        if tid in EXECUTIVE_PAGE_TEMPLATES:
            return copy.deepcopy(EXECUTIVE_PAGE_TEMPLATES[tid]["example"])
        from presentation_template_designs import template_design_catalog
        rec = template_design_catalog(tid)
        ex_page = (rec.get("example") or {}).get("pages", [{}])[0]
        return {
            "id": "main-tpl",
            "block": "template_design",
            "design": rule["template_id"],
            "include_heading": False,
            "content": copy.deepcopy(ex_page.get("content") or {}),
        }
    if target == "ui.ft_chart":
        asset = rule["ft_asset"]
        from presentation_chart_assets import describe_chart_asset
        desc = describe_chart_asset(asset)
        ex = copy.deepcopy(desc.get("example") or {})
        return {
            "id": "main-chart",
            "block": "ft_chart",
            "asset": asset,
            "data": ex.get("data", {}),
            "options": {
                **ex.get("options", {}),
                "legend_position": "top",
                "show_values": True,
                "highlight_categories": [],
            },
        }
    clean = target.removeprefix("ui.")
    entry = UI_BLOCKS.get(clean)
    if entry and isinstance(entry.get("example"), dict):
        return copy.deepcopy(entry["example"])
    return {"id": "main-vis", "block": clean}


_ASCII_KW_RE = re.compile(r"^[a-z0-9_.\-/ ]+$")


def _kw_matches(kw: str, low: str) -> bool:
    k = kw.casefold()
    if k not in low:
        return False
    if _ASCII_KW_RE.match(k):
        return bool(re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", low))
    return True


_MARKETING_ILL_CUES = (
    "营销", "推广", "宣传", "活动", "发布", "品牌", "路演", "招商", "海报",
    "传播", "获客", "种草", "运营", "大会", "推介", "展示",
    "marketing", "promo", "campaign", "launch", "brand", "keynote", "showcase", "event",
)
_EXECUTIVE_ILL_CUES = (
    "高管", "领导", "管理层", "执委会", "董事会", "汇报", "评审", "决策", "战略",
    "立项", "复盘", "周报", "月报", "季度", "经营", "述职",
    "executive", "board", "leadership", "review", "decision", "strategy", "steering",
)
_DENSE_BUFFER_CUES = (
    "密集", "信息量大", "复杂", "多维", "长链路", "机制", "体系", "架构", "全景",
    "缓冲", "秀肌肉", "痛点", "转型", "蓝图", "愿景", "拆解", "协同", "方案",
    "dense", "complex", "architecture", "blueprint", "mechanism", "overview", "buffer",
)
_FORBIDDEN_ILL_CUES = (
    "对账", "核算表", "台账", "报销", "审批单", "申请单", "申请表", "发票", "凭证", "账龄", "财务明细",
    "reconciliation", "ledger", "invoice", "approval form", "application form",
)


def evaluate_illustration_proposal(
    intent: str,
    *,
    audience_context: dict | None = None,
    audience_profile: str | dict | None = None,
    density: str = "auto",
    primary_target: str | None = None,
    has_theme_pack: bool = False,
    page_role: str | None = None,
) -> dict:
    """Determine whether a slide should proactively use illustrations, propose styles to the user first, or abstain.

    Policy (HTR User-Confirmed Interactive Gate):
    - Marketing / promo / campaign / event / launch decks: proactively recommend illustrations & orbital radial aesthetics.
    - Executive / board / review decks: NEVER silently insert illustrations. When information density is high and a
      cognitive buffer illustration would genuinely help audience absorption ("秀肌肉" + lowering fatigue), emit
      `mode="propose_to_user_before_inserting"` with `requires_user_confirmation=True`, a friendly proposal prompt,
      and 2–3 concrete style candidates for explicit user approval before drawing.
    - Pure accounting / verbatim forms / locked enterprise cover shells: `mode="forbidden"`.
    """
    low_intent = str(intent or "").casefold()
    aud_blob = ""
    if isinstance(audience_profile, str):
        aud_blob += " " + audience_profile.casefold()
    elif isinstance(audience_profile, dict):
        aud_blob += " " + " ".join(str(v) for v in audience_profile.values()).casefold()
    if isinstance(audience_context, dict):
        aud_blob += " " + " ".join(str(v) for v in audience_context.values()).casefold()
    full_text = f"{low_intent} {aud_blob}"

    role_low = str(page_role or "").strip().lower()
    dens_low = str(density or "auto").strip().lower()
    prim = str(primary_target or "").strip()

    # 1. Hard forbidden zones: verbatim forms, pure accounting ledgers, or overriding locked Theme Pack cover shells
    if prim in {"ui.form_template"} or any(c in low_intent for c in _FORBIDDEN_ILL_CUES):
        return {
            "mode": "forbidden",
            "scene_class": "accounting_or_verbatim",
            "silent_insert_allowed": False,
            "requires_user_confirmation": False,
            "reason": "纯财务核算明细表或原样审批单据以核数与执行保真为第一目标，不插入概念插画干扰扫描。",
            "recommended_blocks": [],
            "style_candidates": [],
        }
    if has_theme_pack and role_low in {"cover", "divider", "ending"}:
        return {
            "mode": "forbidden",
            "scene_class": "locked_theme_pack_shell",
            "silent_insert_allowed": False,
            "requires_user_confirmation": False,
            "reason": "当前已启用锁定企业母版（Theme Pack），封面/章节外壳由母版接管，不插入满屏底图覆盖母版。",
            "recommended_blocks": [],
            "style_candidates": [],
        }

    is_marketing = any(c in full_text for c in _MARKETING_ILL_CUES)
    is_executive = any(c in full_text for c in _EXECUTIVE_ILL_CUES) or not is_marketing
    is_dense = (
        dens_low in {"dense", "high", "heavy"}
        or any(c in low_intent for c in _DENSE_BUFFER_CUES)
        or len(low_intent) >= 48
    )

    # 2. Marketing / Promo / Campaign / Event -> proactive recommendation
    if is_marketing:
        return {
            "mode": "proactive_recommend",
            "scene_class": "marketing_promo_event",
            "silent_insert_allowed": True,
            "requires_user_confirmation": False,
            "reason": "检测到营销/推广/宣传/活动场景，插画与放射聚焦视觉能显著提升传播记忆度与画面张力。",
            "recommended_blocks": [
                "ui.editorial_split",
                "ui.radial_focus_map (variant='orbital_burst')",
                "ui.hero_backdrop",
                "ui.spot_card_grid",
            ],
            "style_candidates": [
                {
                    "id": "editorial_hero_cover",
                    "name": "大气原画底图 + 高对比遮罩封面/章节视觉",
                    "block": "ui.hero_backdrop",
                    "params": {"scrim_side": "left"},
                    "best_for": "发布会、品牌开场、战略定调封面与章节过门页",
                },
                {
                    "id": "orbital_burst_radial",
                    "name": "轨道放射聚焦图（营销增长/生态卖点聚焦）",
                    "block": "ui.radial_focus_map",
                    "params": {"variant": "orbital_burst"},
                    "best_for": "核心卖点辐射、增长引擎、产品矩阵与活动核心议题呈现",
                },
                {
                    "id": "editorial_concept_split",
                    "name": "杂志级图文分栏插画（左观点右概念原画）",
                    "block": "ui.editorial_split",
                    "params": {"side": "right", "ratio": "52:48"},
                    "best_for": "品牌故事、场景痛点共鸣、活动亮点宣传页",
                },
            ],
        }

    # 3. Executive / Board / Review with high information density -> Propose-Before-Inserting Gate!
    if is_executive and (is_dense or prim in {"ui.editorial_split", "ui.annotated_illustration", "ui.spot_card_grid", "ui.hero_backdrop"}):
        candidates = [
            {
                "id": "minimal_concept_buffer_split",
                "name": "样式 A · 极简概念插画缓冲分栏（ui.editorial_split）",
                "block": "ui.editorial_split",
                "params": {"side": "right", "ratio": "58:42", "fit": "contain"},
                "preview_desc": "左侧保留 14pt 结构化核心论点，右侧以克制单色系概念插画留出视觉呼吸窗，不加花哨渐变、不抢数据主次。",
            },
            {
                "id": "annotated_mechanism_cutaway",
                "name": "样式 B · 无字剖面原画 + 原生引线批注（ui.annotated_illustration）",
                "block": "ui.annotated_illustration",
                "params": {"layout_mode": "both"},
                "preview_desc": "将密集文字拆解为中央干净剖面示意图 + 两侧自动对齐原生 PowerPoint 批注卡，帮助领导一眼抓清模块与因果关系。",
            },
            {
                "id": "native_architectural_metaphor",
                "name": "样式 C · 纯原生战略屋/放射隐喻（零外部插画）",
                "block": "ui.house_pillars" if any(k in low_intent for k in ("支柱", "体系", "战略", "房型", "框架")) else "ui.radial_focus_map",
                "params": {} if any(k in low_intent for k in ("支柱", "体系", "战略", "房型", "框架")) else {"variant": "orbital_burst"},
                "preview_desc": "用标准简洁战略屋或 κ-Curve 放射弧呈现高质感视觉表达，100% 原生形状可改、最克制稳妥。",
            },
        ]
        return {
            "mode": "propose_to_user_before_inserting",
            "scene_class": "executive_dense_buffer",
            "silent_insert_allowed": False,
            "requires_user_confirmation": True,
            "user_proposal_prompt": (
                "我发现这个页面的信息量比较密集，需要加一些插画来为听众的信息摄取的过程增加些缓冲，"
                "我设计了几个样式，你看看，如果可以的话我们就放进去："
            ),
            "reason": "高管汇报中严禁 AI 静默插入插画；本页信息密度偏高，可先向用户展示 3 套克制视觉缓冲样式，经确认后再落页。",
            "recommended_blocks": [c["block"] for c in candidates],
            "style_candidates": candidates,
        }

    # 4. Normal/low-density executive slide -> stay crisp without unsolicited illustrations
    return {
        "mode": "not_needed",
        "scene_class": "executive_standard",
        "silent_insert_allowed": False,
        "requires_user_confirmation": False,
        "reason": "常规高管汇报数据/进度/简明结论页直接用文字说明、图表或原生表格最清晰，无需额外插入插画。",
        "recommended_blocks": [],
        "style_candidates": [],
    }


def _carrier_modality_for_rule(rule_dict: dict) -> str:
    t = rule_dict.get("target", "")
    if rule_dict.get("family") == "editorial_illustration":
        return "illustration"
    if rule_dict.get("kind") == "ft_chart" or t in {"ui.budget_bridge", "ui.composition_bar", "ui.small_multiples"}:
        return "chart"
    if t in {"ui.evidence_table", "ui.form_template"}:
        return "table"
    if t == "ui.custom_svg":
        return "custom_svg"
    if rule_dict.get("kind") == "template_design":
        return "template"
    return "diagram"


def route_visual(
    intent: str,
    *,
    data_shape: str = "",
    used_blocks: list[str] | None = None,
    top_k: int = 4,
    features: dict | None = None,
    audience_profile: str | dict | None = None,
    audience_context: dict | None = None,
    bd_context: dict | None = None,
    comparison_group_id: str | None = None,
    prev_comparison_group: str | None = None,
    density: str = "auto",
    has_theme_pack: bool = False,
    theme_dark_canvas: bool = False,
    deck_skin_lock: dict | str | None = None,
) -> dict:
    """Translate an abstract reporting idea into concrete topology/chart/custom_svg recommendations + variants + icons.

    Integrates Visual Semantic Compiler (VSC v0.36.0):
    - Non-compensatory Kleene 3-valued hard gates when `features` are provided (blocked assets cannot win).
    - Extensible `audience_profile` & `bd_context` modulation slots with [-1, 1] clamp & neutral zero fallback.
    - Scale-invariant Nested Logit family probabilities (immune to Red Bus / Blue Bus IIA dilution).
    - M05 feature-error-box dominance certification & cross-slide `comparison_group_id` repetition exemption.
    """
    if not isinstance(intent, str) or not intent.strip():
        raise ValueError("route requires a nonempty --intent describing what this slide needs to prove or explain")
    from presentation_semantic_compiler import (
        certify_m05_dominance,
        compute_nested_family_probabilities,
        evaluate_asset_gates,
        infer_routing_features,
        load_asset_registry,
        load_visual_policy,
        normalize_audience_context,
        normalize_audience_profile,
        normalize_bd_context,
        resolve_asset_profile,
        score_asset_utility,
    )

    low = intent.casefold()
    shape = (data_shape or "").strip().lower()
    used_clean = [u.strip().removeprefix("ui.") for u in (used_blocks or []) if u and u.strip()]
    prev_block = used_clean[-1] if used_clean else None
    used_counts: dict[str, int] = {}
    for u in used_clean:
        used_counts[u] = used_counts.get(u, 0) + 1

    policy = load_visual_policy()
    registry = load_asset_registry()
    scoring_model = policy.get("scoring_model") or {}
    aud_info = normalize_audience_profile(audience_profile, scoring_model=scoring_model)
    aud_ctx_info = normalize_audience_context(
        audience_context,
        legacy_audience_profile=audience_profile,
        scoring_model=scoring_model,
    )
    bd_info = normalize_bd_context(bd_context)

    eff_group = (comparison_group_id or bd_info.get("comparison_group_id") or "").strip() or None
    prev_group = (prev_comparison_group or "").strip() or None
    series_exempt = bool(bd_info.get("series_consistency")) or bool(eff_group and prev_group and eff_group == prev_group)

    # Combine audience context (or legacy profile) + BD context vectors into [-1, 1]^3
    aud_vec = aud_ctx_info["combined_vector"] if aud_ctx_info["active"] else aud_info["vector"]
    eff_ctx = [
        max(-1.0, min(1.0, float(aud_vec[i]) + float(bd_info["vector"][i])))
        for i in range(3)
    ]
    ctx_active = any(abs(v) > 1e-9 for v in eff_ctx)
    eff_features = infer_routing_features(intent, shape, explicit_features=features if isinstance(features, dict) else None)
    has_features = bool(eff_features)

    dim_info = _detect_dimensions_and_variants(intent)
    suggested_icons = _suggest_icons(intent, limit=5)

    scored = []
    blocked_candidates: list[dict] = []
    not_assessable_summary: list[dict] = []
    warned_alternatives: dict[str, int] = {}

    # Pre-scan gates so alternatives suggested by triggered warnings can receive a clean semantic boost
    rules_all = _all_routing_rules()
    gates_cache: list[dict] = []
    for rule in rules_all:
        target_id = rule.get("template_id") or rule.get("ft_asset") or rule["target"]
        gate = evaluate_asset_gates(target_id, eff_features if has_features else None, policy=policy)
        if rule.get("ft_asset") and not gate["blocked_rules"] and not gate["warning_rules"]:
            base_gate = evaluate_asset_gates(rule["target"], eff_features if has_features else None, policy=policy)
            if base_gate["is_blocked"] or base_gate["warning_rules"]:
                gate = base_gate
        gates_cache.append(gate)
        if has_features:
            for wr in gate["warning_rules"]:
                for alt in wr.get("alternatives") or []:
                    warned_alternatives[alt] = warned_alternatives.get(alt, 0) + 1

    verbatim_required = bool(
        (eff_features.get("verbatim_carrier") is True)
        or (isinstance(aud_ctx_info, dict) and (aud_ctx_info.get("formalized_constraints") or {}).get("verbatim_carrier_required"))
    )
    VERBATIM_ALLOWED_TARGETS = frozenset({"ui.form_template"})

    for rule, gate in zip(rules_all, gates_cache):
        target_id = rule.get("template_id") or rule.get("ft_asset") or rule["target"]

        # Guard against ui.status_track on non-status parallel-concept or chronological-history slides
        if rule["target"] == "ui.status_track" and eff_features.get("has_status_or_risk") is False:
            blocked_candidates.append({
                "target": rule["target"],
                "ft_asset": None,
                "template_id": None,
                "blocked_rules": [{
                    "id": "STATUS-TRACK-SEMANTIC-GUARD",
                    "reason": "ui.status_track 会硬编码「已完成/推进中/风险 N 项」分组标题，不适用于文化解读/并列要点/历年时间线页面。",
                    "alternatives": ["ui.card_grid", "ui.interval_timeline"],
                }],
            })
            continue

        # Non-compensatory full-pool verbatim_carrier gate (applies to ALL assets including newly added charts!)
        if verbatim_required and rule["target"] not in VERBATIM_ALLOWED_TARGETS:
            blocked_candidates.append({
                "target": rule["target"],
                "ft_asset": rule.get("ft_asset"),
                "template_id": rule.get("template_id"),
                "blocked_rules": list(gate["blocked_rules"]) + [{
                    "id": "VERB-01-FULL-POOL",
                    "reason": "verbatim_carrier=true 强制保留原始表单/单据字段，禁止抽象改写为图表或概念图示，仅允许 ui.form_template。",
                    "alternatives": ["ui.form_template"],
                }],
            })
            continue

        if has_features and gate["is_blocked"]:
            blocked_candidates.append({
                "target": rule["target"],
                "ft_asset": rule.get("ft_asset"),
                "template_id": rule.get("template_id"),
                "blocked_rules": gate["blocked_rules"],
            })
            continue

        if has_features and gate["gate_status"] == "not_assessable" and gate["missing_evidence_fields"]:
            not_assessable_summary.append({
                "target": target_id,
                "missing_evidence_fields": gate["missing_evidence_fields"],
            })

        score = 0.0
        matched_kw = []
        for kw, wt in rule["keywords"].items():
            if _kw_matches(kw, low):
                score += wt
                matched_kw.append(kw)
        if shape and shape in rule.get("data_shapes", ()):
            score += 9.0
            matched_kw.append(f"shape:{shape}")

        # Boost elastic match when explicit dimensions match this rule
        det = dim_info["detected"]
        # Cognitive carrier detection: numeric bridge / financial arithmetic vs workflow swimlane
        _has_workflow_cue = any(k in low for k in ("泳道", "流程", "流转", "交接", "审批", "工单", "步骤", "环节", "阶段"))
        _has_finance_cue = any(k in low for k in ("费用", "成本", "金额", "预算", "年费", "单价", "摊算", "测算", "拆算", "拆账", "席位", "报价", "差额", "节省", "净省", "核算"))
        _has_num_bridge = bool(re.search(r"(?:从\s*\d[\d,\.]*.*?(?:降|增|减|到|至)\s*\d[\d,\.]*)|(?:-\s*\d[\d,\.]*.*?(?:→|->))", low))
        _num_tokens = re.findall(r"\d[\d,\.]*\s*(?:万|亿|千|元|%|点|人|席位)?", low)
        if rule["target"] == "ui.swimlane_flow" and _has_finance_cue and not _has_workflow_cue:
            # Suppress lone '部门'/'角色' false-positive triggering swimlane on financial comparisons
            if set(matched_kw).issubset({"部门", "角色", "多阶段", "行列"}):
                score = 0.0
                matched_kw = []
        if rule["target"] == "ui.budget_bridge" and (_has_num_bridge or (len(_num_tokens) >= 2 and any(k in low for k in ("净省", "节省", "降到", "降至", "增减", "摊算链")))):
            score += 10.0
            matched_kw.append("signal:numeric_bridge")
        if rule["target"] == "ui.evidence_table" and _has_finance_cue and any(k in low for k in ("前后", "对比", "明细", "列出", "按", "各部门", "摊算", "拆算", "核算", "席位")):
            score += 7.5
            matched_kw.append("signal:financial_table")
        # 5-Axis Semiotic Fit Guard (v2/v3/v4): prevent L3 Heavy house_pillars from hijacking L1 operational checklists/scope lists
        _has_checklist_cue = any(k in low for k in ("清单", "明细", "运维职责", "职责清单", "工作范围", "维护清单", "任务清单", "checklist", "duty list", "scope list", "o&m scope", "maintenance scope"))
        _has_explicit_house_cue = any(k in low for k in ("战略屋", "房型图", "顶层设计", "战略蓝图", "三层架构", "house_pillars", "strategy house"))
        if _has_checklist_cue and not _has_explicit_house_cue:
            if rule["target"] == "ui.house_pillars":
                score = max(0.0, score - 12.0)
            elif rule["target"] in {"ui.evidence_table", "ui.business_capability_map", "ui.card_grid"}:
                score += 6.5
                matched_kw.append("signal:semiotic_light_scope")
        if det.get("cols") and det.get("rows") and rule["target"] == "ui.swimlane_flow":
            if any(k in low for k in ("泳道", "部门", "角色", "流转", "交接")):
                score += 6.0
        if det.get("grid_rows") and det.get("grid_cols"):
            if rule["target"] == "ui.risk_heatmap" and any(k in low for k in ("风险", "概率", "热力")):
                score += 7.0
            elif rule["target"] == "ui.swot_grid" and "swot" in low:
                score += 7.0
            elif rule["target"] == "ui.value_matrix" and any(k in low for k in ("矩阵", "格")) and not any(k in low for k in ("风险", "热力", "swot")):
                score += 6.0
        if det.get("step_count") and rule["target"] == "ui.step_sequence":
            score += 5.0

        # Anti-monotony deck rhythm penalty (with series-consistency exemption for isomorphic groups)
        rule_key = rule.get("template_id") or rule.get("ft_asset") or rule["target"].removeprefix("ui.")
        base_key = rule["target"].removeprefix("ui.")
        rep_penalty = 0.0
        rep_note = None
        if not series_exempt:
            if prev_block and (prev_block == rule_key or (rule["kind"] == "ui_block" and prev_block == base_key)):
                rep_penalty += 5.5
                rep_note = f"上一页刚用过 {prev_block}，为避免视觉疲劳已降低权重"
            cnt = used_counts.get(rule_key, 0) + (used_counts.get(base_key, 0) if rule["kind"] == "ui_block" and rule_key != base_key else 0)
            if cnt >= 2:
                rep_penalty += 3.0 * cnt
                rep_note = f"本套汇报已使用 {cnt} 次 {rule_key}，建议换用互补形态"
        elif prev_block and (prev_block == rule_key or (rule["kind"] == "ui_block" and prev_block == base_key)):
            rep_note = f"同构比较组（{eff_group or 'series_consistency'}）已豁免相邻页复用惩罚，保持跨页视觉口径一致"

        # Soft semantic compiler utility, warning demotion, and policy-suggested alternative boost
        profile = resolve_asset_profile(target_id, fallback_family=rule["family"], registry=registry)
        warn_cnt = len(gate["warning_rules"]) if has_features else 0
        base_u, _ = score_asset_utility(profile["capability_phi"], [0.0, 0.0, 0.0], warning_count=warn_cnt, scoring_model=scoring_model)
        ctx_u, eff_w = score_asset_utility(profile["capability_phi"], eff_ctx, warning_count=warn_cnt, scoring_model=scoring_model)
        ctx_delta = (ctx_u - base_u) if ctx_active else 0.0
        warn_score_pen = 8.5 * warn_cnt if has_features else 0.0
        alt_boost = 3.0 if (has_features and score > 0 and warned_alternatives.get(target_id, 0) > 0 and warn_cnt == 0) else 0.0
        vsc_mod = (2.5 * ctx_delta) if ctx_active else 0.0

        final_score = score - rep_penalty - warn_score_pen + alt_boost + vsc_mod
        scored.append((final_score, score, rule, matched_kw, rep_note, gate, profile, ctx_u, eff_w))

    if not scored:
        raise ValueError("all candidate visual assets were blocked by hard semantic policy gates")

    scored.sort(key=lambda x: (-x[0], -x[1], -x[7], x[2]["target"], x[2].get("template_id") or x[2].get("ft_asset") or ""))

    # Honest abstention when zero keywords or data_shapes matched (never fake a score=0 winner)
    abstained = scored[0][1] <= 0
    if abstained:
        confidence = "low"
        abstain_reason = (
            "No visual keyword or data_shape signal matched this intent; "
            "choose carrier directly by first principles (prose / diagram / chart / table) instead of trusting a score=0 fallback."
        )
    elif scored[0][1] >= 9.0:
        confidence = "high"
        abstain_reason = None
    else:
        confidence = "medium"
        abstain_reason = None

    # If zero keywords matched, rotate clean low-precondition fallback pool (excluding custom_svg & onion_layers)
    if abstained:
        fallback_pool = [
            "ui.card_grid", "ui.evidence_table", "ui.step_sequence",
            "ui.kpi_strip", "ui.bridge_gap",
        ]
        pool_idx = {t: idx for idx, t in enumerate(fallback_pool)}
        cand_items = [item for item in scored if item[2]["target"] in pool_idx]
        if cand_items:
            cand_items.sort(key=lambda it: (
                used_counts.get(it[2]["target"].removeprefix("ui."), 0),
                1 if (not series_exempt and prev_block == it[2]["target"].removeprefix("ui.")) else 0,
                -it[7] if ctx_active else 0.0,
                pool_idx[it[2]["target"]],
            ))
            full_ranked = cand_items
            picks = cand_items[:top_k]
        else:
            full_ranked = scored
            picks = scored[:max(1, min(top_k, len(scored)))]
    else:
        full_ranked = scored
        picks = scored[:max(1, min(top_k, len(scored)))]

    # Compute IIA-proof Nested Logit probabilities over top shortlist & M05 error-box dominance over FULL feasible pool
    # (NEVER let top_k=1 truncation turn an uncertified tie into strict dominance!)
    def _rank_utility(it) -> float:
        return float(it[7]) + 0.15 * max(0.0, float(it[0]))

    shortlist_for_nest = [
        {
            "id": it[2].get("template_id") or it[2].get("ft_asset") or it[2]["target"],
            "family": it[6]["family"],
            "utility": _rank_utility(it),
        }
        for it in picks
    ]
    nested_probs = compute_nested_family_probabilities(
        shortlist_for_nest,
        tau=float(scoring_model.get("family_nested_tau", 0.5)),
        temperature=float(scoring_model.get("temperature", 1.0)),
    )
    eff_w_ref = full_ranked[0][8]
    u1 = _rank_utility(full_ranked[0])
    u2 = max((_rank_utility(it) for it in full_ranked[1:]), default=None) if len(full_ranked) >= 2 else None
    m05_dom = certify_m05_dominance(
        u1, u2, eff_w_ref, feature_error_b=float(scoring_model.get("m05_feature_error_b", 0.04))
    )
    m05_dom["evaluated_feasible_pool_size"] = len(full_ranked)

    def _format_pick(entry, include_skeleton: bool) -> dict:
        fscore, raw_score, rule, mkw, rnote, gate, profile, ctx_u, _ = entry
        clean = rule["target"].removeprefix("ui.")
        sem = BLOCK_SEMANTICS.get(clean, {})
        item_key = rule.get("template_id") or rule.get("ft_asset") or rule["target"]
        out = {
            "target": rule["target"],
            "ft_asset": rule.get("ft_asset"),
            "family": rule["family"],
            "label": rule["label"],
            "score": round(fscore, 1),
            "vsc_utility": round(ctx_u, 4),
            "nested_probability": nested_probs["item_probabilities"].get(item_key),
            "gate_status": gate["gate_status"],
            "matched_signals": mkw,
            "visual_encoding": rule["visual_encoding"],
            "elastic_variants": rule["variants"],
            "focus_cue": sem.get("focus_cue", "仅高亮 1–2 处主要矛盾节点，其余 80% 保持黑灰白"),
            "pair_with": sem.get("pair_with", []),
            "anti_pattern": rule["anti_pattern"],
        }
        if has_features and gate["warning_rules"]:
            out["policy_warnings"] = gate["warning_rules"]
        if has_features and gate["review_rules"]:
            out["policy_reviews"] = gate["review_rules"]
        if rule.get("template_id"):
            out["template_id"] = rule["template_id"]
        if rnote:
            out["diversity_warning"] = rnote
        if include_skeleton:
            out["starter_skeleton"] = _starter_skeleton(rule)
        return out

    primary = _format_pick(picks[0], include_skeleton=True)
    alternatives = [_format_pick(p, include_skeleton=False) for p in picks[1:]]
    composition = _detect_composition(intent, [(it[0], it[1], it[2], it[3], it[4]) for it in scored])

    # Layer 1-4 Joint (Archetype, Skin) algorithmic selection + whole-deck skin coherence lock
    from presentation_ui_styles import recommend_visual_skin
    skin_context = aud_ctx_info if aud_ctx_info.get("active") else audience_context
    # Audience normalization handles preferences and constraints, not the scene
    # declaration. Pass it through just as the explicit storyline path does.
    if isinstance(audience_context, dict) and isinstance(audience_context.get("scene_brief"), dict):
        skin_context = {**skin_context, "scene_brief": audience_context["scene_brief"]}
    skin_rec = recommend_visual_skin(
        primary["target"],
        intent,
        features=features,
        audience_context=skin_context,
        audience_profile=aud_info,
        density=density,
        has_theme_pack=bool(has_theme_pack),
        theme_dark_canvas=bool(theme_dark_canvas),
        deck_skin_lock=deck_skin_lock,
    )
    primary["recommended_skin"] = skin_rec["recommended_skin"]
    primary["skin_family"] = skin_rec["active_skin_family"]
    if skin_rec["skin_param"] and skin_rec["recommended_skin"] and isinstance(primary.get("starter_skeleton"), dict):
        primary["starter_skeleton"][skin_rec["skin_param"]] = skin_rec["recommended_skin"]

    # Attach compact lazy Asset Rationale summaries on primary + top-2 alternatives
    try:
        from presentation_experience import compact_rationale_summary
        for cand in [primary, *alternatives[:2]]:
            if not isinstance(cand, dict):
                continue
            lookup_id = cand.get("ft_asset") or cand.get("template_id") or cand.get("target")
            if lookup_id:
                rs = compact_rationale_summary(str(lookup_id))
                if rs:
                    cand["rationale_summary"] = rs
    except Exception:
        pass

    deck_diversity = None
    if used_clean and not series_exempt:
        distinct = len(set(used_clean))
        if len(used_clean) >= 3 and distinct <= 2:
            deck_diversity = (
                f"当前已用 {len(used_clean)} 页仅出现 {distinct} 种视觉形态 ({', '.join(sorted(set(used_clean)))})，"
                f"存在模板单调轮换风险；本页优先切入 `{primary['target']}`" + (f" ({primary['ft_asset']})" if primary.get("ft_asset") else "")
            )

    # Cross-modality counterfactual check (breaks anchoring before drafting: prose vs diagram vs chart vs table)
    primary_mod = _carrier_modality_for_rule(picks[0][2])
    rival_by_mod: dict[str, dict] = {}
    for entry in scored:
        mod = _carrier_modality_for_rule(entry[2])
        if mod in {"diagram", "chart", "table"} and mod != primary_mod and mod not in rival_by_mod:
            r_dict = entry[2]
            rival_by_mod[mod] = {
                "target": r_dict["target"],
                "ft_asset": r_dict.get("ft_asset"),
                "label": r_dict["label"],
                "score": round(entry[0], 1),
            }
        if len(rival_by_mod) >= 2:
            break
    # Carrier #1: Structured Prose & Narrative Explanation is ALWAYS a first-class competitor for background/rationale/context
    prose_cues = ("背景", "合同", "基线", "为什么", "机制", "策略", "原理", "定义", "说明", "解释", "前提", "来历", "预案", "思路")
    if any(k in intent for k in prose_cues):
        rival_by_mod["prose"] = {
            "target": "ui.kpi_strip + 结构化文字说明(ui.callout_banner)",
            "ft_asset": None,
            "label": "文字说明与解释（核心大数锚定 + 完整自然短句讲清背景/策略/来历）",
            "score": round(float(picks[0][0]) * 0.9, 1),
        }
    # Special anti-anchoring prompt when shallow pie/doughnut or pyramid wins
    special_challenge = None
    prim_asset = primary.get("ft_asset") or primary.get("target")
    if prim_asset in {"chart.pie", "chart.doughnut"}:
        special_challenge = "饼图仅适合 ≤4 项单层静态占比：若存在源→去向流转（如 AI 用量/预算/物料分配）请优先评估 chart.sankey（桑基流量图），二维占比评估 chart.marimekko，排序比较评估 chart.ordered-bar / ui.composition_bar。"
    elif prim_asset == "ui.pyramid_tiers":
        special_challenge = "金字塔仅适合自底向上体量递减的严格分级：请做去框表测，评估 ui.evidence_table（分档精确对照）、ui.funnel_flow（逐层流失转化）或 chart.ordered-bar（真实数值大小）是否更直观。"
    elif primary_mod == "diagram":
        special_challenge = "去框表测：图示模板仅承接思路/逻辑/机制/路径/权责；若本页只是交代 3–4 个背景大数或策略原因，优先用「文字说明与解释（kpi_strip + 短句说明）」；若核心是纯数字摊算/费用增减，改用 table 或 chart。"
    elif primary_mod == "table":
        special_challenge = "表格反问：先问领导是否真需现场逐格核数——若仅是背景大数（如合同总额/人数/均摊），直接用「文字说明与解释（kpi_strip + 2 句说明）」绝不硬塞带依据列的核算表；若看趋势/分布/增减桥则配 chart。"
    else:
        special_challenge = "图表反问：核实是否存在更专业的图种（如流向用 chart.sankey、重尾分布用 chart.histogram+density_overlay），并确认坐标/柱标签是否写成人话业务含义、旁侧是否补足文字说明解释策略来历。"

    cross_modality_check = {
        "primary_modality": primary_mod,
        "principle": "四类载体分工：文字说明呈背景机制 · 图示呈思路逻辑 · 图表呈量化分析 · 表格呈精确论据",
        "rival_by_modality": rival_by_mod,
        "anti_anchoring_prompt": special_challenge,
    }

    illustration_proposal = evaluate_illustration_proposal(
        intent,
        audience_context=audience_context,
        audience_profile=audience_profile,
        density=density,
        primary_target=primary.get("target"),
        has_theme_pack=bool(has_theme_pack),
    )

    n_tpl_rules = sum(1 for r in rules_all if r.get("template_id"))
    n_ft_rules = sum(1 for r in rules_all if r.get("ft_asset"))
    n_ui_rules = sum(1 for r in rules_all if not r.get("template_id") and not r.get("ft_asset"))
    n_icons = len(SEMANTIC_ICONS)
    return {
        "intent": intent,
        "data_shape": shape or "auto",
        "abstain": abstained,
        "confidence": confidence,
        "abstain_reason": abstain_reason,
        "routable_assets": {
            "elastic_topologies": n_ui_rules,
            "ft_charts": n_ft_rules,
            "bespoke_svg": 1,
            "structural_templates": n_tpl_rules,
            "semantic_icons": n_icons,
            "style_variants": 24,
        },
        "abstract_to_visual_steps": [
            "1. 先分三类载体再选型：思路/逻辑/机制/流程用图示（必过去框表测）；量化规律/增减/分布/流向用图表；精确摊算/多维核对用指标卡+原生表格",
            "2. 拒绝阉割维数：先用参数化弹性变式（如 6×5 泳道、S 形 8 步、4×4 矩阵、纵横切换），超 9pt 极限再拆页或升 ui.custom_svg",
            "3. 多图组合不溢不挤：同页最多 1 主 + 1 辅，用 65:35 非对称 split（辅栏支持 stack 纵向叠加）与 focus_role='focal'/'context'",
            f"4. 文本四化与皮肤锁定：数字进图/进表/进 sparkline、贴 {n_icons} 枚内置语义图标；图示随逻辑变化，皮肤按 skin_recommendation + deck_skin_lock 全稿统一",
        ],
        "dimension_analysis": dim_info,
        "suggested_icons": suggested_icons,
        "primary_recommendation": primary,
        "cross_modality_check": cross_modality_check,
        "illustration_proposal": illustration_proposal,
        "skin_recommendation": skin_rec,
        "deck_skin_lock_next": skin_rec["deck_skin_lock_next"],
        "alternatives": alternatives,
        "composition_suggestion": composition,
        "deck_diversity_advice": deck_diversity,
        "semantic_compiler": {
            "version": "0.36.0",
            "feasible_count": len(scored),
            "blocked_candidates": blocked_candidates,
            "not_assessable_summary": not_assessable_summary[:8],
            "family_probabilities": nested_probs["family_probabilities"],
            "audience_profile": aud_info,
            "audience_context": aud_ctx_info,
            "bd_context": bd_info,
            "effective_context_vector": [round(v, 4) for v in eff_ctx],
            "m05_dominance": m05_dom,
            "series_consistency_exempt": series_exempt,
            "comparison_group_id": eff_group,
        },
    }


def compact_route_payload(routed: dict) -> dict:
    """Return a high-signal ~3 KB CLI view of route_visual() without 13 KB VSC telemetry bloat."""
    prim = routed.get("primary_recommendation") or {}
    prim_compact = {
        k: prim[k]
        for k in ("target", "ft_asset", "template_id", "label", "score", "matched_signals",
                  "elastic_variants", "anti_pattern", "recommended_skin", "starter_skeleton")
        if k in prim and prim[k] is not None
    }
    alts = [
        {k: a[k] for k in ("target", "ft_asset", "template_id", "label", "score") if k in a and a[k] is not None}
        for a in (routed.get("alternatives") or [])[:3]
    ]
    out = {
        "intent": routed.get("intent"),
        "abstain": bool(routed.get("abstain")),
        "confidence": routed.get("confidence", "medium"),
        "primary_recommendation": prim_compact,
        "alternatives": alts,
        "cross_modality_check": routed.get("cross_modality_check"),
        "illustration_proposal": routed.get("illustration_proposal"),
        "dimension_analysis": routed.get("dimension_analysis"),
        "skin_recommendation": routed.get("skin_recommendation"),
        "deck_skin_lock_next": routed.get("deck_skin_lock_next"),
        "suggested_icons": (routed.get("suggested_icons") or [])[:4],
    }
    if routed.get("abstain_reason"):
        out["abstain_reason"] = routed["abstain_reason"]
    if routed.get("deck_diversity_advice"):
        out["deck_diversity_advice"] = routed["deck_diversity_advice"]
    if routed.get("composition_suggestion"):
        out["composition_suggestion"] = routed["composition_suggestion"]
    sc = routed.get("semantic_compiler") or {}
    if sc.get("blocked_candidates"):
        out["blocked_count"] = len(sc["blocked_candidates"])
    return out
