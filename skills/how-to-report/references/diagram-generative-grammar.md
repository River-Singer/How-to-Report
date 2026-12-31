# 全画布点—矢量线生成文法与双图差分审计规范（`diagram-generative-grammar` · v1.5）

> **第一性原理**：任意图示乃至整张 PPT 画布，本质上都是一个由**信息点（Points $P_i$）+ 明线（显式矢量 $\vec{V}_{\text{exp}}$）+ 暗线（隐式知觉矢量 $\vec{V}_{\text{imp}}$）**构成的二维认知矢量场，叠加**注意力重力、象征隐喻与信息传递效率**三层规律（Arnheim · Tversky · Bylinskii/Matzen/Fosco · Gestalt · Mayer）。本规范同时服务于 **制作侧（选型与手绘 SVG 骨架）** 与 **审计侧（双图差分与明暗方向核验）**。

---

## 一、全画布四层统一法则（做图 & 审图共用）

1. **视觉起点与重心律（$P_{\text{anchor}}$）**：
   - 优先级：`中心辐射核 / 双极对抗核` > `强视觉质量焦点`（$M_1 \ge 1.38 M_2$ 且位于中上部）> **默认左上阅读重力起点**（$\Phi(p) = 0.65\frac{y_0}{H} + 0.35\frac{x_0}{W}$）。
   - **双图差分铁律（$\mathcal{F}_{\text{actual}} \ominus \mathcal{F}_{\text{intent}}$）**：**视觉起点 `#1` 必须与本页核心论点/目标对齐**！禁止出现“头重脚轻”——把支撑案例/明细画成占 60–75% 面积的大块并劫持左上第一眼，而把真正的目标/结论压成最底部不足 25% 的薄条（触发 `PV_INTENT_VISUAL_GRAVITY_MISMATCH`）。
2. **因果箭向与明暗一致律**：
   - **明线禁止与阅读重力逆行**：水平自左向右排布的步骤框，实体箭头必须朝右（`→`）或形成顺时针闭环；严禁画出朝左（`←`）的逆行箭头（触发 `PV_EXPLICIT_VS_IMPLICIT_DIRECTION_CONFLICT`）。
   - **实心箭头严格表因果/先后（因 → 果）**：若页面表达“由正反案例推导出行动目标”，禁止从“行动目标”向“历史案例”发射实心箭头（因果倒置，触发 `PV_CAUSAL_VECTOR_INVERSION`）；应改用 **“例证 → 中心目标”向心汇入箭**，或采用 **无箭头细连线** 表示支撑归属关系。
   - **拒绝伪流程静态六边形**：双尖对称六边形无方向指向（`PV_STATIC_HEXAGON_NO_FLOW`），表达递进必须改用**单向凹口燕尾箭（Chevron）**或显式箭头。
3. **六类隐式暗线（`Implicit Vectors`）与避坑**：
   - `contour_slope`（金字塔腰线底→顶收敛 / 漏斗顶→底收束）；
   - `radial_centroid`（三圆相交交汇核→各圆心向外辐射）；
   - `semantic_pointer`（文本“见左下图/右图/如下”优先提升目标激活序）；
   - `ordinal_chain` / `similarity_pair`（同序 `01→02→03` 与跨象限同模态配对；**避免 `2×2` 棋盘异模态对角错排造成 `PV_DARKLINE_X_CROSSING` 视线交叉**）；
   - `alignment_spine`（同行/同列齐平导轨；**禁止把真实截图放于说明卡上方或左侧造成 `PV_IMAGE_BEFORE_CONTEXT_INVERSION` 先图后文**）；
   - `salience_gradient`（主次视觉落差引力）。

---

## 二、三层正交架构（骨架 × 组件 × 皮肤）与 60+ 原生 `ui.*` 组件总图谱

> **严格概念边界（对标前端 UI/UX 架构，消除“皮肤”歧义）**：
> - **L1 · 点—线认知矢量骨架（`Point–Vector Topology`）**：由 `point_vector_field.py` + `presentation_gaze_ir.py` + `saliency_gate.py` 统一治理点、明线、6 类暗线、双图差分重心与因果箭向；
> - **L2 · 语义图示组件（`UI Component / Archetype`，60+ 原生 `ui.*`）**：把 L1 的 7 大点—线骨架封装为开箱即用的原生可编辑组件（相当于前端组件库 / Storybook）；**制稿一律先查下表调 L2 原生组件**，仅超出表达范围时才手绘 `ui.custom_svg`；
> - **L3 · 视觉主题皮肤（`Visual Skin / Theme Pack / Tokens`）**：`Theme Pack` + `palettes.json` + `tokens` + `brief.custom_skin` 负责配色、字体、圆角/阴影/描边工艺与企业母版外壳；**换 L3 皮肤不破坏 L1 点—线逻辑骨架与 L2 组件结构**。

| L1 点—线骨架 & 审美诉求 | 矢量场目标形态 | L2 现成原生 `ui.*` 语义图示组件（全量实名可直调） |
| :--- | :--- | :--- |
| **1. 单主干贯穿场**<br>（“有条理 / 逻辑清晰 / 顺畅”） | 一条不断裂的水平/折线主轴串联全部核心点，零交叉、零孤岛 | **流程/递进**：`ui.chevron_flow`、`ui.step_sequence`、`ui.process_flow`、`ui.input_platform_output`（输入×平台×产出）、`ui.vsm_flow`、`ui.data_lineage_flow`、`ui.bpmn_gateway_flow`<br>**泳道/时序**：`ui.swimlane_flow`、`ui.service_blueprint`、`ui.sequence_diagram`、`ui.interval_timeline`、`ui.status_track`、`ui.milestone_wave`、`ui.gantt_roadmap`、`ui.workstream_roadmap` |
| **2. 树形分流 / 归因展开场**<br>（“一源多端 / 拆解清晰”） | 一点总领向 `N` 端有序扇出分流，或由果溯因树状展开 | `ui.fork_paths`、`ui.triage_flow`、`ui.decision_tree`、`ui.issue_tree`、`ui.tree_diagram`、`ui.digital_tree`、`ui.okr_cascade`、`ui.org_chart`、`ui.mind_map`、`ui.fishbone_cause`、`ui.governance_escalation` |
| **3. 中心辐射 / 交汇张力场**<br>（“有张力 / 核心突出”） | 中心核心点稳占视觉 `#1`，向四周/双翼放射或交汇（**注意：例证推导目标用无箭头连线或向心汇入箭，禁由目标向历史案例打实心箭**） | `ui.radial_focus_map`、`ui.hub_spoke`、`ui.venn_overlap`（三圆相交辐射）、`ui.onion_layers`（同心圈层）、`ui.entity_topology`、`ui.organic_split_focus` |
| **4. 曲率 / 闭环驱动场**<br>（“灵动 / 有节奏 / 迭代演进”） | 顺时针弧线/闭环飞轮打破单调方格，主路径仍保持零交叉 | `ui.cycle_loop`、`ui.causal_loop`、`ui.two_phase_loop`、`ui.state_transition`、`ui.kappa_flow_track` |
| **5. 轮廓收敛 / 梯度层阶场**<br>（“有层次 / 一眼抓重点”） | 视觉质量幂律递减（$M_1 \ge 1.40 M_2$），梯形/漏斗腰线自然形成收敛暗线 | `ui.pyramid_tiers`、`ui.funnel_flow`、`ui.convergent_funnel_arc`、`ui.maturity_ladder`、`ui.architecture_frame`、`ui.house_pillars`（仅 L3 三层承重架构）、`ui.porter_value_chain` |
| **6. 双极对抗 / 正交平衡场**<br>（“强对比 / 稳重 / 正式”） | 左右冷暖双极对称或正交矩阵骨架，左右力矩差 $\le 0.15$，无斜线穿插 | **双极/变迁**：`ui.pros_cons_balance`、`ui.as_is_to_be`、`ui.bridge_gap`、`ui.dimension_compare`、`ui.editorial_split`<br>**正交矩阵**：`ui.quadrant_matrix`、`ui.value_matrix`、`ui.decision_matrix`、`ui.raci_matrix`、`ui.risk_heatmap`、`ui.relationship_matrix`、`ui.swot_grid`、`ui.business_capability_map`、`ui.kanban_board`、`ui.risk_mitigation_rows` |
| **7. 专项实操与图证组件**<br>（对话 / 目录 / 实景 / 财务） | 高频业务实操的原生语义化载体 | `ui.chat_dialogue`（真气泡对话）、`ui.folder_anatomy`（目录/Skill 解剖）、`ui.paired_evidence_card`（1 对 1 同构图证）、`ui.budget_bridge`、`ui.composition_bar`、`ui.stage_table_with_rules`、`ui.executive_dashboard`、`ui.small_multiples` |

---

## 三、高频原生图示快选 + 回退手绘 `custom_svg` 七套标准骨架坐标配方

**原则**：优先直调原生 `ui.*` 图示（避免纯堆 `structured_list_card` 退化成文字墙）；若业务拓扑超出原生组件，手绘 `ui.custom_svg` 严禁画“无箭头等大方格子堆叠”，须按下方标准几何骨架（`viewBox="0 0 1180 H"`）构造并必过 `check-svg`：

1. **三段输入—处理—产出管线（`1180×420`）**：左列 `x=0..320` + 右指箭头 `x=330..366` + 中央焦点处理列 `x=376..804`（蓝/深色高亮）+ 右指箭头 `x=814..850` + 右列 `x=860..1180`。
2. **一源 N 端扇出分流（`1180×120` 顶条 + 下方对齐列）**：顶部通栏深色机制条 `rect(40,2,1100,40)` → 中央垂直干线 `x=590, y=42..58` → 水平总线 `y=58` → `N` 条垂直支线带下指尖三角（尖端 `(cx, 78)`，两肩 `(cx±6, 68)`）直落下方 `N` 个编号列头。
3. **单向凹口燕尾流程（`1180×130`）**：每段用 6 顶点凹口多边形（首段左端平直、右侧凸尖 `tip=22`；后续段左侧内凹 `notch=+22`、右侧凸尖 `+22`），严禁画左右双尖对称六边形。
4. **中心目标 + 左右双翼（`1180×460`）**：正中大面积核心目标中枢 `x=420..760`（高对比度，稳占视觉 `#1`）；左右两翼各 `x=0..350`、`x=830..1180` 放紧凑正反论据；**若论据推导目标，采用“翼 → 中枢”向心细箭或无箭头圆角折线连线（禁中枢向历史案例打实心箭）**。
5. **顺时针闭环飞轮（`1180×300`）**：中心深色圆核 `(590,150, r=68)` + 外环顺时针 4 段 `<path d="M ... A r,r 0 0,1 ...">` 圆弧带切向三角形箭头 + 四角顺时针序数卡（`01 左上 → 02 右上 → 03 右下 → 04 左下`）配细虚线辐条连接圆核。
6. **金字塔 / 漏斗梯形收敛（`1180×380`）**：3–4 层居中对称梯形，每层宽度等差递减 `Δw=180..220`（顶层宽 `240`，底层宽 `880`），两侧自然形成底→顶收敛轮廓暗线，顶层设强调色。
7. **公式/构成合成图（`A + B = C`，`1180×240`）**：左 `A` 与中 `B` 之间放等比加号圆徽章 `+`，右侧放等号/粗箭头 `=` / `→` 指向高亮合成结果 `C`（面积大于单项 `A/B` 以锚定视觉终点）。

> **三角箭头几何铁律（防画反）**：右指箭头 `points="x_base,y-h  x_tip,y  x_base,y+h"` 必满足 `x_tip > x_base`；下指箭头必满足 `y_tip > y_base`；完成后一律跑 `report_engine.py check-svg` 拦截反向箭头、文字越界与 `<9pt` 缩放字号。
