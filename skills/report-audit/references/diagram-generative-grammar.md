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

> **三角箭头几何铁律（防画反）**：右指箭头 `points="x_base,y-h  x_tip,y  x_base,y+h"` 必满足 `x_tip > x_base`；下指箭头必满足 `y_tip > y_base`；完成后一律跑 `report_engine.py check-svg` 拦截反向箭头、文字越界、正文渐变与 `<9pt` 缩放字号。

---

## 四、双轨制图执行协议：Plan A（内置 `ui.*`）→ Plan B（规范手绘 `ui.custom_svg` 精绘工艺）

> **反隐形技巧铁律**：Skill 中不存在任何“未写明却默认高手才会的秘籍”。所有制稿者（无论强弱模型）一律严格执行公开的 **Plan A → Plan B** 双轨协议：

### Plan A（默认首选 · 覆盖 85–90% 页面：直接调用 L2 内置 `ui.*` 积木）
- 常规流程、输入×平台×产出、闭环飞轮、步序卡、群聊交互、图文对照、规则明细表一律优先直调 L2 内置积木，并善用内置控高/排版参数：
  - **防溢出控高旋钮**：`ui.chevron_flow`、`ui.input_platform_output`、`ui.cycle_loop`、`ui.step_sequence`、`ui.paired_evidence_card` 均已支持公开参数 `compact: true` 与 `max_height: <px>`；
  - **多栏分节与先文后图**：`ui.section_band` 的 `entries` 支持 `columns: 2`（4 项自动 2×2 网格，放进窄分栏也不爆宽）；2–3 列实景截图优先设 `ui.paired_evidence_card` `orientation: "context_top"`（上文说明卡 + 下全宽清晰大图，避免横向压成邮票且严格遵循先文后图）；
  - **同页去重铁律**：同一套“输入→核查→输出”内容用 1 个主积木讲清即可，禁止上方画 `input_platform_output`、下方又重复堆一张同等信息的 `evidence_table` + `callout_banner` 把页面撑爆；`verdict_strip` 只在确需收敛总结的页面使用，不机械每页都加。

### Plan B（显式升级通道 · `ui.custom_svg` 精绘标准作业程序）
- **准入条件（何时允许切 Plan B）**：**仅当**本页承载内置 `ui.*` 积木无法无损表达的专属空间隐喻或复合结构时（如：居中横贯双极分水岭“双刃剑”对比图、跨层异构系统/物理设备拓扑、定制公式合成+多端分流全景），方可在该页声明进入 Plan B 手绘 `ui.custom_svg`；严禁把普通列表或现成循环图偷懒改成无箭头方格 SVG。
- **Plan B 六条可复现手绘工艺（让任意模型稳定画出咨询级原生 SVG）**：
  1. **1:1 槽位画布映射**：主图通栏固定 `viewBox="0 0 1180 <H>"`，`<H>` 按页内实际可用高度精确取值（单图全占正文 `H=460..500`，顶部机制条 `H=110..135`，半页复合图 `H=220..280`），同时在 `custom_svg` 块上显式写 `"aspect_ratio": round(1180 / H, 3)` 与 `"fit": "contain"`，杜绝等比压扁缩字；
  2. **先立点—线骨架，后填节点文案**：先画好唯一主视觉起点、显式正向箭头（严禁逆向箭与“目标→历史案例”因果倒置）与分栏网格坐标，再填入文字；
  3. **三档字号 + 顶部 10–15% 语义色胶囊 KPI 锚点（消灭平权灰框）**：每张案例/要点卡顶部配 1 枚窄高对比胶囊（如深蓝 `#1D4263` / 强调蓝 `#0077C8` / 风险红 `#CB333B`，白字 `13.5–14px` Bold）+ 右侧同行**定量/关键结论亮色标粗**（`14–15px` Bold）+ 下方 1–2 行平实灰黑正文（`12.5–13.5px`，确保缩放后 `>=9pt`）；语义彩色面积总计控在 `10–15%`；
  4. **纯色扁平 + 细描边 + 零渐变硬锁**：正文 SVG **绝对禁止 `<linearGradient>` / `<radialGradient>`**（`check-svg` 与 `doctor` 均硬阻断 `DOC_BODY_GRADIENT_FORBIDDEN`）；仅使用纯色填充（白 `#FFFFFF`、浅灰 `#F8FAFC`、深灰蓝 `#1D4263`、强调蓝 `#0077C8`、风险红 `#CB333B`）与 `1.0–1.5px` 细描边；
  5. **防溢出宽度心算与显式分行公式**：每行可用净宽 `avail_w = box_w - 28`；按中文每字 `font_size × 1.02` px、英文/数字 `font_size × 0.58` px 估算行宽，超限时必须手拆多个 `<text>` 行（垂直行距 `dy = 1.38 × font_size`），严禁整段不换行冲出边框；
  6. **强制过 `check-svg` 全绿验收**：写完即跑 `report_engine.py check-svg --svg assets/<name>.svg --slot-width <W> --slot-height <H> --card-radius 0`，必须同时通过 `too_small=0`、`clipped=0`、`overlap=0`、`shape_clipped=0`、`card_collision=0`、`vector_error_count=0`、`gradient_blocked=false`（`valid: true`）后方准写入 `author.json`。
- **Plan B 完整可抄作业范例（居中分水岭双极对抗 + 下方收敛目标，零渐变 · 零因果倒置 · `1180×490`）**：
  ```xml
  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 490">
    <!-- 1. 上半部左右分列案例区 (y=0..308): 左正极 x=0..565 / 右反极 x=615..1180, 每侧 3 卡高 94px 间距 13px -->
    <!-- 每卡结构: 白底细边 + 左上语义胶囊(w=132,h=24) + 同行亮色结论(14.5px Bold) + 下方2行正文(13px, dy=19) -->
    <rect x="0" y="0" width="565" height="94" fill="#FFFFFF" stroke="#0077C8" stroke-width="1.2"/>
    <rect x="12" y="10" width="132" height="24" fill="#0077C8"/>
    <text x="78" y="26.5" font-size="13.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">正面案例一</text>
    <text x="156" y="27" font-size="14.5" font-weight="700" fill="#0077C8">核心结论与量化提效 50%+</text>
    <text x="12" y="56" font-size="13" fill="#334155">第一行具体业务场景与人机协作机制说明（控制在 36 字内）。</text>
    <text x="12" y="76" font-size="13" fill="#334155">第二行可核验结果与把关边界。</text>
    <!-- 右侧警示卡同构, 主色换 #CB333B, 放置于 x=615..1180 -->
    <!-- 2. 居中横贯纯色蓝红双向分水岭箭头 (y=324..376, 严禁用 linearGradient!) -->
    <polygon points="0,350 48,324 48,339 512,339 512,361 48,361 48,376" fill="#0077C8"/>
    <polygon points="1180,350 1132,324 1132,339 668,339 668,361 1132,361 1132,376" fill="#CB333B"/>
    <rect x="512" y="330" width="156" height="40" fill="#1D4263"/>
    <text x="590" y="355.5" font-size="16" font-weight="700" fill="#FFFFFF" text-anchor="middle">核心双极主题</text>
    <text x="275" y="355" font-size="14" font-weight="700" fill="#FFFFFF" text-anchor="middle">正向价值与提效</text>
    <text x="905" y="355" font-size="14" font-weight="700" fill="#FFFFFF" text-anchor="middle">安全风险与警示</text>
    <!-- 3. 向下收敛箭头 (由双极例证指向底部行动目标, 顺因果因→果!) + 底部高亮目标栏 (y=394..486) -->
    <polygon points="590,392 581,378 599,378" fill="#1D4263"/>
    <rect x="0" y="396" width="1180" height="90" fill="#EDF5FC" stroke="#1D4263" stroke-width="1.5"/>
    <rect x="0" y="396" width="1180" height="28" fill="#1D4263"/>
    <text x="16" y="415" font-size="14.5" font-weight="700" fill="#FFFFFF">落地行动目标（核心主张）</text>
    <text x="16" y="449" font-size="14" fill="#0F172A">左栏正向举措 · 清晰可执行动作</text>
    <text x="610" y="449" font-size="14" fill="#0F172A">右栏风控底线 · 常态宣贯与把关</text>
  </svg>
  ```
