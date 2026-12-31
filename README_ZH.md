<div align="center">

# How-to-Report

**面向 Claude Code / Codex / Cursor / Antigravity 的原生可编辑 PPT 汇报 Skill 套件**

*先想清楚汇报逻辑，再用 4 套排版特征值风格编译 100% 原生可编辑 PowerPoint（DrawingML），并经干净上下文独立盲审*

<p>
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<p>
  <img src="https://img.shields.io/badge/%E7%89%88%E6%9C%AC-v1.7.0-0F4C81?style=flat-square" alt="Release v1.7.0" />
  <a href="https://github.com/River-Singer/How-to-Report/actions/workflows/ci.yml"><img src="https://img.shields.io/badge/CI-GitHub%20Actions-15803D?style=flat-square" alt="CI" /></a>
  <img src="https://img.shields.io/badge/PowerPoint-100%25%20%E5%8E%9F%E7%94%9F%20DrawingML-0F4C81?style=flat-square" alt="100% 原生 DrawingML" />
  <img src="https://img.shields.io/badge/%E4%BD%8D%E5%9B%BE%E6%95%B0-%3Cp%3Apic%3E%20%3D%3D%200-15803D?style=flat-square" alt="0 位图" />
  <img src="https://img.shields.io/badge/%E6%8E%92%E7%89%88%E9%A3%8E%E6%A0%BC-4%20%E5%A5%97%E7%89%B9%E5%BE%81%E5%80%BC%E7%9F%A9%E9%98%B5-0077C8?style=flat-square" alt="4 套排版特征值风格" />
  <img src="https://img.shields.io/badge/%E8%AE%A1%E7%AE%97%E9%97%A8%E7%A6%81-18%2F18%20PASS-15803D?style=flat-square" alt="18/18 计算门禁通过" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square" alt="Python 3.10+" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/%E6%8E%88%E6%9D%83-%E9%9D%9E%E5%95%86%E4%B8%9A%E5%8D%8F%E8%AE%AE%20v1.0-6B7280?style=flat-square" alt="授权协议" /></a>
</p>

[4 套风格实机成图](#4-套排版特征值风格实机成品) · [30 秒开始](#30-秒开始) · [为什么是 HTR](#为什么是-how-to-report) · [平台支持](#平台支持) · [工作原理与点线盲审](#工作原理与点线引力场盲审) · [资产图谱](#组件图谱) · [三个 Skill](#包含的三个-skill) · [授权协议](#授权协议)

</div>

---

**How-to-Report（HTR）** 把高管级汇报拆成三段可验证的工程闭环：**业务发现与逻辑成案 → 计算布局与原生 DrawingML 编译 → 干净上下文独立盲审**。不再依赖写死坐标的固定模板，而是用 5 维**排版特征值（`brief.layout_style`）**解耦骨架与设计语言——同一份内容，一行参数切换四套风格：

- **`classic_grid`（经典商政网格，默认）** —— 纯白底、90° 锐直角、结构化边框与色轨，适合集团管理层、外方评审与正式上行汇报
- **`soft_capsule_bento`（柔和胶囊便当盒）** —— 雾灰底 `#F3F6FA`、无边框 `rx=18` 白色便当盒卡片与全圆角胶囊标签，适合产品发布、数字化专题与创新汇报
- **`heterogeneous_topology`（异构切角拓扑）** —— 切角八边形容器、六边形编号徽章、双锋菱形分水岭与高张力 κ-Curve 曲线，适合架构推演、技术战略与机制解析
- **`frameless_swiss`（无边框瑞士极简）** —— 暖白宣纸底 `#FAF9F5`、90% 去边框化发丝线排版与出版级留白，适合咨询研报、战略白皮书与深度论述

> **企业母版安全边界**：当显式挂载企业私有 `.pptx` 母版（`brief.theme_pack`）时，系统自动锁定企业母版外壳与克制商政规范，不触发公包自由风格漂移。

---

## 4 套排版特征值风格实机成品

> 以下全部展示图均由**同一份脱敏业务 `author.json`**，仅改动 1 行 `brief.layout_style` 编译为纯原生 `.pptx`（`<p:pic> == 0`），再由本机 **Microsoft PowerPoint COM** 实机导出，零 PS 后期、零静态贴图。

### 一份内容 · 四套设计语言同页对照

<img src="docs/images/showcase/style-eigenvalues-4way.png" alt="同一份 author.json 在 classic_grid、soft_capsule_bento、heterogeneous_topology、frameless_swiss 四套特征值下的同页实机对照" width="100%" />

### Style 01 · Classic Grid（经典商政网格）

纯白画布 · 0px 锐直角 · 清晰边框与深蓝左轨，严谨克制，适配绝大多数企业与跨文化正式汇报。[`下载原生 .pptx`](examples/layout-styles-showcase/HTR_Style01_Classic_Grid.pptx)

<img src="docs/images/showcase/style-01-classic-grid.png" alt="Style 01 Classic Grid 经典商政网格四页实机成图" width="100%" />

### Style 02 · Soft Capsule Bento（柔和胶囊便当盒）

雾灰底板 `#F3F6FA` 衬托无边框 `rx=18` 白色便当盒卡片，搭配全圆角胶囊标与柔化连线，轻量现代、呼吸感强。[`下载原生 .pptx`](examples/layout-styles-showcase/HTR_Style02_Soft_Capsule_Bento.pptx)

<img src="docs/images/showcase/style-02-soft-capsule-bento.png" alt="Style 02 Soft Capsule Bento 柔和胶囊便当盒四页实机成图" width="100%" />

### Style 03 · Heterogeneous Topology（异构切角拓扑）

打破“一页全矩形”单调感：八边形切角面板 + 六边形节点标 + 双锋菱形分水岭 + 椭圆星轨与扫掠 κ-Curve 有向曲线。[`下载原生 .pptx`](examples/layout-styles-showcase/HTR_Style03_Heterogeneous_Topology.pptx)

<img src="docs/images/showcase/style-03-heterogeneous-topology.png" alt="Style 03 Heterogeneous Topology 异构切角拓扑四页实机成图" width="100%" />

### Style 04 · Frameless Swiss（无边框瑞士极简）

暖白宣纸 `#FAF9F5` + 极细水平发丝线 + 90% 裸排字体阶梯，靠留白和格式塔间距建构秩序，呈现国际咨询与出版杂志质感。[`下载原生 .pptx`](examples/layout-styles-showcase/HTR_Style04_Frameless_Swiss.pptx)

<img src="docs/images/showcase/style-04-frameless-swiss.png" alt="Style 04 Frameless Swiss 无边框瑞士极简四页实机成图" width="100%" />

<details>
<summary><b>展开查看：中英双语量化图表（IBCS 瀑布桥）与视线引导曲线实机样例</b></summary>

<br />

<table>
  <tr>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-waterfall.png" alt="中文高管 IBCS 瀑布桥与单席账拆解" />
      <br /><sub><b>中文平实议论版（<code>微软雅黑</code> · <code>zh-CN</code>）</b>：5 步 IBCS 瀑布桥 + 右侧单席核算栏</sub>
    </td>
    <td width="50%">
      <img src="docs/images/showcase/exec-en-waterfall.png" alt="英文高管自适应瀑布桥与资金逻辑页" />
      <br /><sub><b>英文高管自适应版（<code>Arial</code> · <code>en-US</code>）</b>：<code>Kicker + Action Title</code> + 英文财务标注</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-gaze-flow.png" alt="中文认知视线流 ui.kappa_flow_track" />
      <br /><sub><b>认知视线引导（<code>ui.kappa_flow_track</code>）</b>：原生 <i>G</i>² κ-Curve 曲线牵引视线直指红色卡点</sub>
    </td>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-gaze-funnel.png" alt="中文汇聚漏斗弧 ui.convergent_funnel_arc" />
      <br /><sub><b>汇聚策略图（<code>ui.convergent_funnel_arc</code>）</b>：多痛点汇聚中枢平台并承接量化成效</sub>
    </td>
  </tr>
</table>

</details>

---

## 30 秒开始

### 第一步：克隆仓库并安装依赖

```bash
git clone https://github.com/River-Singer/How-to-Report.git
pip install -r How-to-Report/skills/how-to-report/runtime/ppt-engine/requirements.txt
```

### 第二步：10 秒本地验真（一键生成上面 4 份实机 PPTX）

```bash
python How-to-Report/examples/layout-styles-showcase/build_4styles_showcase.py
```

在 Microsoft PowerPoint 或 WPS 中打开生成的任意一份 `.pptx`，按 **`Ctrl+A`**：所有八边形切角、圆角便当盒、贝塞尔曲线箭头、时间轴与文本框均为 **100% 原生可编辑 DrawingML（`<p:pic> == 0`）**，可直接双击改字、拖动与换色。

### 第三步：把 Skill 交给你的 AI 助手

直接复制下面任一提示词给 **Claude Code / Codex / Cursor / Antigravity**（替换路径与主题即可）：

```text
请先读取 [仓库路径]/skills/how-to-report/SKILL.md，再根据 [材料路径] 制作一份汇报 PPT：
- 汇报对象：[例如：公司管理层 / 评审委员会 / 客户高管]
- 汇报目的：[例如：推动方案决策 / 阶段复盘 / 数字化能力专题介绍]
- 汇报语言：[中文 / 英文]
- 排版风格：[classic_grid（默认） / soft_capsule_bento / heterogeneous_topology / frameless_swiss]
- 公司模板：[可选：本地 .pptx 企业母版路径，挂载后自动锁定企业母版风格]
- 输出目录：[仓库外的任意可写目录]

请先通过 BD 六维扫描给出《汇报方案.md》和事实来源分级（L1–L4）确认逻辑与页数，再生成 100% 原生可编辑 PPTX，并调用 [仓库路径]/skills/report-audit/SKILL.md 完成干净上下文独立盲审。
```

> **风格口语切换示例**：无需记忆枚举名，直接说「帮我用**柔和胶囊便当盒风**做一份产品介绍」「用**异构切角拓扑风**画架构汇报」「用**无边框瑞士极简风**做咨询研报」，AI 会自动映射到对应 `brief.layout_style`。

---

## 核心能力与适用场景

- **逻辑先于排版（BD 六维扫描 + `L1–L4` 来源账本）**：面对零散文档、会议纪要与 Excel 台账，先提炼核心矛盾、正反权衡与缺口清单，输出书面议论体《汇报方案.md》；不编数、不套话、强制高中生可读性把关。
- **全量原生视觉资产**：内置 **92 个活跃积木**（含 **66 种弹性拓扑** + 6 大高管复合图示原语 + 3 类操作手册积木 + 2 类实景图证积木）、**68 种 FT 量化图表**、**25 套整页骨架模板**、**24 套正交视觉皮肤**与 **82 枚语义图标**；纯 Python 精确测字（`0.0 ULP` 位级等价快路径），杜绝溢出与遮挡。
- **中英跨文化双轨 + 五维术语一致性**：中文党政/国企上行汇报自动走简洁名词化标题（定语 + 中心名词）与左分支假设性行文；英文/外方高管汇报走 `Kicker + Action Title` 主干前置；`brief.glossary` 自动拦截全稿术语漂移。
- **企业母版抽取 + Excel/CSV 活数据绑定**：支持将公司现有 `.pptx` 母版抽取为本地 `Theme Pack`（封面/封底/页眉页脚/保密栏/字体自动锁定），并绑定本地 `.xlsx`/`.csv` 一键刷新数值与图表。

| 典型汇报场景 | 推荐 `report_type` | 推荐 `layout_style` | HTR 重点保障 |
|---|---|---|---|
| **管理层预算与立项拍板** | `decision` | `classic_grid` | IBCS 瀑布桥 + 正反权衡 + 决策前提与反证同屏披露 |
| **集团/党政专题介绍与机制汇报** | `explain` | `classic_grid` / `soft_capsule_bento` | 中文简洁名词标题 + 场景先行后机制 + 零口号空话 |
| **数字化/技术架构与流程推演** | `proposal` | `heterogeneous_topology` | 异构拓扑符号 + 多栏管线/时序/泳道 + 100% 原生矢量可改 |
| **战略研判与咨询白皮书** | `advisory` | `frameless_swiss` | 外部独立标杆 + 政策双锚点 + 极简出版级留白 |
| **问题复盘与根因诊断** | `diagnosis` | `classic_grid` | `t-1 → t0 → BAU` 因果链 + 鱼骨/分水岭对比 + 不可省略分母 |
| **企业标准模板对外/对内正式交付** | 任意 | `theme_pack`（自动锁定） | 严格遵循公司母版外壳、保密等级栏与品牌字体 |

---

## 为什么是 How-to-Report？

| 维度 | 网页端 AI PPT 工具<br><sub>（Gamma / Tome / Canva AI）</sub> | HTML / Markdown 幻灯片<br><sub>（Marp / Slidev / 网页截图转 PPT）</sub> | **How-to-Report（HTR）**<br><sub>（Agent Skill + 计算排版 + 原生 DrawingML）</sub> |
|---|---|---|---|
| **起点与思考深度** | 一句话直接套页，易空话堆砌 | 需人工提前整理结构与文案 | **先过 BD 六维扫描与《汇报方案.md》，带 `L1–L4` 证据账本** |
| **PowerPoint 原生编辑** | 复杂图示常压成静态 PNG 或错位 | 偏浏览器播放，导出 PPTX 难二次精修 | **100% 原生 DrawingML（`<p:pic> == 0`），每个形状/文字/图表直接改** |
| **版面风格与多样性** | 少数固定卡片模板来回套用 | 依赖手写 CSS / HTML | **4 套正交排版特征值 + 92 积木 + 68 FT 图表，一行参数整体换装** |
| **企业母版与数据联动** | 偏公版网页主题，改数靠手动贴图 | 难以对齐公司标准 `.pptx` 母版 | **抽取本地公司 `.pptx` 为 Theme Pack + 绑定 `.xlsx`/`.csv` 一键刷新** |
| **质量与逻辑把关** | 生成即止，同一模型自卖自夸 | 依赖人工逐页肉眼查错 | **确定性 `measure`/`doctor` + 点—线引力场 v2 + SHA-256 独立盲审** |

---

## 平台支持

HTR 基于开放 Markdown `SKILL.md` + 零外部服务纯 Python 引擎，支持所有具备本地文件与命令行能力的 AI 编程/工作助手：

| 平台 | 支持方式 | 备注 |
|---|---|---|
| **Claude Code** | 读取 `skills/how-to-report/SKILL.md` 与 `skills/report-audit/SKILL.md` | 支持子代理隔离盲审 |
| **Antigravity** | 本地工作区直接加载，内置 `how-to-report` / `report-audit` 协同 | 支持 Windows COM 实机验图 |
| **Codex / OpenCode** | 克隆仓库后在提示词中指向 `SKILL.md` 即可 | 纯 CLI 零寻路 `O(1)` 契约 |
| **Cursor / Windsurf** | 将 `skills/` 加入工作区或项目 Rules 引用 | 原生输出仓库外任意目录 |

---

## 工作原理与点线引力场盲审

### 1. 五步确定性工作流 + 干净上下文三尺度盲审

```mermaid
flowchart LR
    A["0. BD 六维扫描<br/>bd_cli.py compile<br/>产出《汇报方案.md》"] --> B["1. O(1) 选型与契约<br/>route + 批量 schema<br/>选择 layout_style"]
    B --> C["2. 计算排版与原生编译<br/>measure --compact → deliver<br/>导出 100% 原生 PPTX"]
    C --> D["3. SHA-256 盲审隔离交接<br/>只传 inspect-brief + 实机 PNG<br/>严禁传作者内部草稿"]
    D --> E["4. 干净上下文审计员<br/>(report-audit)<br/>宏观 · 点线引力场 v2 · 微观"]
    E -->|"断链 / 重心倒置 /<br/>图构失配 / 哈希不符"| F["硬阻断交付<br/>外科手术修订"]
    E -->|"全项验真通过"| G["准予交付"]
```

### 2. 点—线视觉引力场引擎 v2（`Point-Vector-Field v2`）

除了防溢出与核对事实，HTR 审计引擎内置基于第一性原理的 **点—线视觉引力场（`point_vector_field.py v2.0`）**，从物理与认知心理学三个维度自动诊断版面是否“逻辑自洽”：

1. **视觉重心与负空间场（VCoM & Whitespace Field）**：计算全页质量加权视觉重心（`visual_center_of_mass`）、重心偏移量（`gravity_bias`）、负空间留白率与节点最小净距；自动捕获“头重脚轻（把核心目标画得不起眼）”与窒息拥挤（`PV_FIELD_CROWDING_SUFFOCATION`）。
2. **量化格式塔四律自动编组（Gestalt 4-Law Grouping）**：在无框（如 `frameless_swiss`）与复杂画布上，按接近性（Proximity）、相似性（Similarity）、连续性（Continuity）与闭合性（Closure）自动识别人类眼中的真实视觉分组与隐形暗线。
3. **语义图 vs 视觉图同构硬校验（Graph Isomorphism Check）**：校验页面意图拓扑与实际渲染矢量拓扑是否同构——拦截「把并列方案画成串行箭头链」「因果页缺失矢量流向」「闭环流缺回流箭」「汇聚双刃剑把箭头画反成发散」四类深层设计失配（`PV_GRAPH_ISOMORPHISM_MISMATCH`）。

### 3. 四套排版特征值参数矩阵

| 特征值维度 | `classic_grid` | `soft_capsule_bento` | `heterogeneous_topology` | `frameless_swiss` |
|---|---|---|---|---|
| **$E_1$ 轮廓曲率 / 形状语法** | `0px` 锐直角矩形 | `rx=18` 圆角 + 全圆角胶囊 | 切角八边形 + 六边形 + 菱形 | 极细发丝线 + 90% 无框 |
| **$E_2$ 画布与容器基底** | 纯白 `#FFFFFF` + 描边卡 | 雾灰 `#F3F6FA` + 零边框白卡 | 纯白 `#FFFFFF` + 切角多边形 | 暖白宣纸 `#FAF9F5` + 裸排 |
| **$E_3$ 矢量连线形态** | 正交折线与直角箭 | 柔化圆端连线与胶囊标 | 椭圆星轨 + 扫掠 κ-Curve | 0.8–1.2px 瑞士细线箭 |
| **$E_4$ 留白与呼吸密度** | 紧凑均衡（商务高密） | 宽舒便当间距 | 聚焦核心强张力 | 极致留白（出版级） |
| **$E_5$ 企业母版交互** | 默认兼容所有母版 | 挂载 `theme_pack` 自动让位 | 挂载 `theme_pack` 自动让位 | 挂载 `theme_pack` 自动让位 |

---

## 组件图谱

<details>
<summary><b>展开查看：92 个活跃积木、68 种 FT 图表与 82 枚语义矢量图标全览</b></summary>

<br />

<table>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/05-argument-diagram-blocks.png" alt="流程、时序、泳道与归因图谱" />
      <br /><sub><b>流程、时序、泳道、BPMN 网关与因果归因</b></sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/07-roadmap-value-blocks.png" alt="矩阵、对比、辩论与决策图谱" />
      <br /><sub><b>对比矩阵、RACI 分工、现状/目标对比与分级拍板卡</b></sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/08-ft-charts-compare-rank.png" alt="68 种量化图表图谱" />
      <br /><sub><b>全量 68 种 FT 量化图表</b>（瀑布桥、马赛克、桑基流、PCHIP 分布与差异标注）</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/11-semantic-icons-gallery.png" alt="82 枚语义矢量图标图谱" />
      <br /><sub><b>82 枚原生矢量图标</b>（支持中英文调用与自由换色）</sub>
    </td>
  </tr>
</table>

</details>

<details>
<summary><b>展开查看：进阶 CLI 命令参考（离线 Storybook / 抽取企业母版 / 刷新 Excel 数据）</b></summary>

```bash
# 查看 4 套排版特征值风格与 24 套视觉皮肤目录
python -B skills/how-to-report/scripts/report_engine.py discover --styles

# 按单页意图路由最贴切的图示/图表
python -B skills/how-to-report/scripts/report_engine.py route --intent "左正例右风险警示，中间双刃剑汇聚底部目标"

# 导出离线交互式组件浏览器（打开 index.html 预览全部 92 积木与 68 图表）
python -B skills/how-to-report/scripts/report_engine.py storybook-export --output /abs/work/storybook

# 抽取公司自有 PPTX 母版为可复用企业 Theme Pack
python -B skills/how-to-report/scripts/report_engine.py draft --extract-theme /abs/corp.pptx --output /abs/work/theme-pack

# 紧凑测字 → 原子交付（含 build --for-audience + doctor + export；本机有 PowerPoint 加 --com）
python -B skills/how-to-report/scripts/report_engine.py measure --compact --input /abs/work/author.json
python -B skills/how-to-report/scripts/report_engine.py deliver --input /abs/work/author.json --output /abs/work/built --pptx /abs/work/report.pptx

# 绑定本地 Excel (.xlsx) 或 CSV 一键刷新数值与图表
python -B skills/how-to-report/scripts/report_engine.py refresh --input /abs/work/author.json --output /abs/work/author.refreshed.json

# 干净上下文独立审计门禁
python -B skills/report-audit/scripts/audit_checklist.py inspect-brief --build-dir /abs/work/built
python -B skills/report-audit/scripts/audit_checklist.py verify --checklist /abs/work/audit-checklist.json --results /abs/work/audit-results.json
```

</details>

---

## 包含的三个 Skill

仓库采用单一源码（`skill-src/`）构建为三个自包含 Skill 包，可单装也可联动（**强烈建议同时安装 `how-to-report` 与 `report-audit`**，以启用完整的干净上下文独立审计门禁；单装 `how-to-report` 须在交付说明中标明未独立审计）：

| Skill 包 | 适用场景 | 入口 |
|---|---|---|
| **How-to-Report** | 从零散材料 → 《汇报方案.md》 → 4 风格 100% 原生可编辑 PPTX 的完整闭环 | [skills/how-to-report/SKILL.md](skills/how-to-report/SKILL.md) |
| **Business Discovery** | 先厘清复杂业务问题、核对事实与决策分岔，暂不急于做 PPT | [business-discovery/SKILL.md](business-discovery/SKILL.md) |
| **Report Audit** | 对任意汇报稿或 PPTX 执行宏观 / 点线引力场 v2 / 微观三尺度独立盲审 | [skills/report-audit/SKILL.md](skills/report-audit/SKILL.md) |

核心文档：[架构基线](docs/architecture-baseline.md) · [组件库与 Storybook](skills/how-to-report/references/ppt-storybook.md) · [汇报材料通用规范](skills/how-to-report/references/report-standard.md) · [点线文法与图示逻辑](skills/how-to-report/references/diagram-generative-grammar.md)

<details>
<summary><b>开发者构建与 SSOT 校验说明</b></summary>

所有源码维护在 `skill-src/` 下，请勿直接手改 `skills/` 与 `business-discovery/`；修改后运行：

```bash
python -X utf8 tools/package_skills.py build
python -X utf8 tools/package_skills.py check
python -X utf8 tools/package_skills.py export-bd
python -X utf8 tools/package_skills.py check-bd
python -X utf8 evaluation/tools/eval_infra.py check-private-boundary
```

</details>

---

## 授权协议

本项目采用 **How-to-Report Non-Commercial Source-Available License v1.0**（非商业源码可用协议），完整条款见 [LICENSE](LICENSE)：

- **非商业免费使用**：个人学习、学术研究、非商业评估可免费下载、运行与修改本项目，须保留版权声明、本协议及 [第三方组件声明](skills/how-to-report/THIRD_PARTY_NOTICES.md)。
- **商业用途须获书面授权**：任何商业用途（包括但不限于营利性企业内部生产使用、商业咨询与对外交付、集成至商业软件 / SaaS / API / AI Agent 平台、付费培训或二次商业分发）均须事先获得著作权人书面授权。
- **商务沟通与商业授权联系**：[allenxujianyang@outlook.com](mailto:allenxujianyang@outlook.com)
