<div align="center">

# How-to-Report

### 拒绝满屏文字墙与死板模板——让 AI 先抓主要矛盾，再交付高管级原生可编辑 PPT

**业务破题（BD） · 视觉路由与弹性绘图引擎（HTR） · 独立盲读审计（Report Audit）**

[为什么选择 HTR](#为什么选择-how-to-report) · [核心能力一览](#五大核心能力) · [视觉图谱预览](#开箱即用的咨询级视觉资产) · [5 步快速上手](#5-步从零散材料到可编辑-pptx) · [安装与使用](#快速开始) · [架构与文档](#文档与发行包)

</div>

---

> **绝大多数 AI 生成的 PPT 都有三大通病**：
> 1. **只会写说明文，不会做论证**——罗列现状、堆砌套话，缺核心判断、缺正反权衡、缺可拍板的请求；
> 2. **只会三四个模板来回换，逼着内容迁就框子**——用户明明是 6 列 5 行的跨部门流程，AI 却为了套进 3×3 模板悄悄删掉一半内容；
> 3. **导出图片死板不可改，或满屏文本框溢出变形**——一改数字就要重做，一换公司母版就全盘崩坏。
>
> **How-to-Report（HTR）就是为了终结这三件事而生的企业级汇报引擎。**

---

## 为什么选择 How-to-Report

| 传统 AI PPT 工具 | How-to-Report（HTR） |
|---|---|
| 拿到材料直接堆字、编数字、套通用花哨模板 | **先用 BD 主矛盾漏斗破题**：锁清汇报对象、尺度与核心分岔，事实与缺口原样保真，绝不编数 |
| 三四个卡片版式整篇轮换，把复杂业务阉割成“三栏要点” | **内置 `route` 视觉路由大脑 + 三层弹性变式**：102 种原生可视化形态自动匹配，6×5 泳道、8 步 S 形、5×5 矩阵直接原生画全 |
| 整页生成不可编辑图片，或手写裸坐标频频重叠截断 | **100% 原生可编辑 PowerPoint（PPTX）**：引擎自动测字排布，字号严守 ≥9pt、零溢出，打开 PPT 每个框线/图标/文字/图表都能直接改 |
| 导出即结束，AI 自己夸自己“完美” | **独立干净上下文盲读审计（Report Audit）**：先脱稿盲读再逐页看成图，过加密哈希与 P0 门禁才放行 |

---

## 五大核心能力

### 1. 先抓主要矛盾，写高管看得进去的「书面议论体」
- **业务发现（BD）两步漏斗**：面对模糊需求或零散文档，先收敛任务尺度，再每轮提炼「3 行主矛盾工作假说 + 1–3 个决定判断翻转的关键分岔问」，答不上来的风险原样锁为 `open_fork`，绝不拿漂亮图表掩盖事实缺口。
- **书面议论体硬标准**：按「论点总结 → 论据 → 逻辑辩论（立靶拆驳与边界让步）→ 四要件拍板请求」组织；自动检测并清除第一人称“我们”、口语套话与“赋能/闭环/抓手”等空词；假设性测算强制使用 **As-Is vs To-Be** 显式对照。

### 2. 102 种原生可视化形态：全量 68 种 FT 量化图表 + 34 种结构/手画拓扑
- **全量 68 种 Financial Times 量化图表（`ui.ft_chart`）+ think-cell 级增强**：覆盖偏差、相关、排序、分布、时序、规模、构成、地理、流向全部 9 大类（含 Marimekko 马赛克、堆叠瀑布、桑基守恒流、散点回归、凹凸排名、子弹达标、分级填色地图等），原生支持 **think-cell 风格图例直标、差异箭头、CAGR 复合增速、跨列括弧、目标/均值/OLS 线性回归参考线（含方程与 R²）与自动汇总公式条**。
- **29 种参数化弹性逻辑拓扑 + 4 种复合结构 + `ui.custom_svg` 无限手画原生 SVG**：步序图、UML 时序图、跨部门泳道图、鱼骨根因、因果分岔、波特价值链、基线延期甘特图、季度工作流路线图、战略屋、分层架构、组织架构、思维导图、金字塔、洋葱圈、离散矩阵、漏斗、维恩、差距桥、As-Is/To-Be 辩论、四要件决策卡……遇到物理设备链路或空间平面图，直接启用 **`ui.custom_svg`** 手画原生矢量图，导出 PowerPoint 后每个图形与文字均可独立编辑。

### 3. 三层弹性变式 + 多图同页组合，彻底告别“内容迁就模板”
- **L1 维数弹性**：泳道图原生支持 **2–8 阶段 × 2–7 泳道（6 列 5 行直接画，绝不砍成 3×3）**；步序图支持 **2–10 步**；时序图 **2–7 生命线 × 2–14 消息**；甘特图 **2–18 任务**；方格矩阵 **2×2 至 5×5**；战略屋 **2–6 支柱**；架构图 **2–7 层**；KPI 指标卡 **1–6 卡**（自带迷你走势 `sparkline` 与达标进度条 `progress`）。
- **L2 形态与方向变式**：少角色多阶段泳道一键切换 `vertical` 纵泳道；6–10 步自动切 **S 形双行折返**；思维导图支持双翼平衡 / 单侧逻辑树；状态轨、占比条、时间轴在窄辅栏自动切换竖向紧凑排布。
- **L3 复杂页面原生混排（`split` + `stack`）**：支持横向 `split` 与列内纵向 `stack` 自由嵌套，引擎自动传播真实槽宽与剩余高度——**“左主 Marimekko/桑基图 + 右辅结论横幅与时间轴”**、**“顶部 KPI 指标条 + 下方图表与决策树”** 一页精准落位、零溢出、主次分明（65:35 非对称聚焦 + `focus_role` 灰阶降噪）。

### 4. `route` 视觉路由大脑 + 74 枚精选语义矢量图标
- **抽象思路一键落图**：运行 `report_engine.py route --intent "..." --used "..."`，引擎自动把抽象汇报想法路由至最贴切的拓扑、FT 图表、手画 SVG 或双图 `split` 组合，提示弹性变式参数并拦截相邻复读与整套单调轮换。
- **74 枚原生矢量图标全链路激活**：覆盖业务、财务、数据、技术、流程、风控、战略、运营 8 大高频场景，支持积木 `icon` 字段（直接写中文如 `"风控"` 或英文 `"shield"`）与手画 SVG `<icon name="shield" .../>` 宏，全部导出为 PowerPoint 原生可编辑矢量路径。

### 5. 企业母版 `Theme Pack` + Excel/CSV 自动刷数 + 盲读审计门禁
- **一键提取公司 PPTX 母版**：`draft --extract-theme` 自动抽取 12 主题色槽、字体、封面/正文/封底角色底图、Logo 与密级栏，全稿图表/拓扑/积木自动继承企业视觉规范，同时死守正文 14pt、底线 ≥9pt 与黑灰白高对比度克制法则。
- **外部数据联动刷新（`refresh`）**：绑定本地 `.xlsx` / `.csv` 单元格与数据表，业务数字更新后一条命令重算全稿事实、图表与瀑布桥，自动递增版本并输出 SHA-256 变更回执。
- **视觉直觉与盲读双重质检**：`measure` / `build` 自动检查溢出、字数、`voice_flags`（文体）、`focus_flags`（主次焦点）与 `visual_flags`（去文本墙与防单调）；再由干净上下文 `report-audit` 盲读内容与渲染 PNG，核验通过才算交付。

---

## 开箱即用的咨询级视觉资产

随包内置 **11 张高清视觉图谱（Contact Sheets）** 与统一视觉资产注册表（164 类注册资产），涵盖全部 **71 个活跃积木**（含 **55 种弹性拓扑**）、**68 种 FT 数据图表**、**74 枚精选语义矢量图标**、**24 套正交视觉皮肤** 与 **25 套整页骨架模板**（19 套标准原型 + 6 套高管非对称计算页型）：

<table>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/05-argument-diagram-blocks.png" alt="步序、时序、流程、泳道与因果归因图谱" />
      <br /><sub><b>弹性流程、时序、泳道与因果归因</b>（支持 6×5 泳道、S 形步序、UML 时序、鱼骨根因）</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/07-roadmap-value-blocks.png" alt="构成、漏斗、矩阵、交集、假设对比与决策图谱" />
      <br /><sub><b>漏斗、矩阵、差距桥、As-Is/To-Be 辩论与四要件决策卡</b></sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/08-ft-charts-compare-rank.png" alt="FT 量化图表与 think-cell 增强图谱" />
      <br /><sub><b>全量 68 种 FT 量化图表 + think-cell 标注/CAGR/OLS/公式条</b></sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/11-semantic-icons-gallery.png" alt="74 枚精选语义矢量图标速查图谱" />
      <br /><sub><b>74 枚精选原生可编辑语义矢量图标</b>（积木 <code>icon</code> 与 SVG <code>&lt;icon/&gt;</code> 宏直通）</sub>
    </td>
  </tr>
</table>

> 也可以随时导出离线交互式组件浏览器：
> ```bash
> python skills/how-to-report/scripts/report_engine.py storybook-export --output /path/to/storybook
> ```

---

## 5 步从零散材料到可编辑 PPTX

```mermaid
flowchart LR
    A[零散材料 / 数据表 / 公司母版] --> B[1. BD 主矛盾破题<br/>定听众 · 抓分岔 · 锁事实]
    B --> C[2. route 视觉路由<br/>抽象思路 → 弹性拓扑 / 68 图表 / 组合]
    C --> D[3. draft & refresh<br/>积木编排 · 套企业母版 · 外链刷数]
    D --> E[4. measure & build<br/>测字防溢出 · 去文本墙 · 导出原生 PPTX]
    E --> F[5. Report Audit<br/>独立盲读 + PNG 逐页验收]
```

核心 CLI 仅需 5 个直观动词（全部通过 `skills/how-to-report/scripts/report_engine.py` 调用）：

```bash
# 1. 把抽象汇报意图精准路由到最贴切的拓扑 / FT 图表 / 双图组合与推荐图标
python -B skills/how-to-report/scripts/report_engine.py route \
  --intent "既要看全局预算构成占比，又要对比 6列5行跨部门割接泳道" \
  --used "fork_paths"

# 2. 按场景/逻辑检索 71 积木（含 55 弹性拓扑）、68 种 FT 图表、74 枚图标、24 套正交皮肤或 25 套整页模板
python -B skills/how-to-report/scripts/report_engine.py discover --charts --category part-to-whole
python -B skills/how-to-report/scripts/report_engine.py discover --icons --category governance

# 3. 初始化草稿，或一键抽取公司 PPTX 母版为可复用 Theme Pack
python -B skills/how-to-report/scripts/report_engine.py draft --init --output /abs/work/author.json
python -B skills/how-to-report/scripts/report_engine.py draft --extract-theme /abs/corp.pptx --output /abs/work/theme-pack

# 4. 极速预检：排版溢出、≥9pt 底线、字数预算、文体规范、焦点主次与去文本墙
python -B skills/how-to-report/scripts/report_engine.py measure --input /abs/work/author.json

# 5. 一键编译原生可编辑 PPTX、渲染每页 PNG 并生成独立审计清单
python -B skills/how-to-report/scripts/report_engine.py build \
  --for-audience --input /abs/work/author.json --output /abs/work/built \
  --geometry-policy computed --pptx /abs/work/report.pptx --render-pngs
```

---

## 快速开始

### 1. 克隆仓库与安装依赖

```bash
git clone https://github.com/River-Singer/How-to-Report.git
pip install -r How-to-Report/skills/how-to-report/runtime/ppt-engine/requirements.txt
```

### 2. 直接交给你的 AI 助手（Claude Code / Codex / Antigravity / Cursor 等）

```text
请读取 [仓库路径]/skills/how-to-report/SKILL.md，基于 [材料路径] 制作一份中文汇报 PPT。
- 汇报对象：[谁，以及本次会议要拍板或达成什么]
- 汇报目的：[希望沟通带来什么决定]
- 企业母版：[可选，本地公司 .pptx 模板路径]
- 输出目录：[仓库外的可写绝对路径]

请先用 BD 主矛盾漏斗厘清核心论点并输出《汇报方案.md》；确认后使用 route 与 HTR 引擎生成原生可编辑 PPTX，渲染 PNG 逐页核查，并派独立上下文完成 Report Audit 验收。
```

---

## 文档与发行包

仓库采用**单一规范源架构**（`skill-src/` 维护源码，统一构建发布为三个开箱即用的 Skill 包）：

| 模块 / 文档 | 说明 | 入口 |
|---|---|---|
| **How-to-Report 主技能包** | 内含 BD + 71 积木 + 68 FT 图表 + 74 图标 + 25 模板 + 24 皮肤 + 原生 PPTX 引擎 | [skills/how-to-report/SKILL.md](skills/how-to-report/SKILL.md) |
| **Business Discovery 独立包** | 轻量独立业务发现技能（不含 PPT runtime，专注主矛盾破题与调查复盘） | [business-discovery/SKILL.md](business-discovery/SKILL.md) |
| **Report Audit 独立审计包** | 干净上下文盲读与成图验收门禁（5 核心 + A8 认知保真） | [skills/report-audit/SKILL.md](skills/report-audit/SKILL.md) |
| **汇报材料通用规范（十条）** | 书面议论体、一页一论点、去文本墙与视觉克制权威标准 | [report-standard.md](skills/how-to-report/references/report-standard.md) |
| **主次焦点与图示选型手册** | 抽象→直观四步法、三层弹性变式、双图组合与图标规范 | [diagram-logic-and-focus.md](skills/how-to-report/references/diagram-logic-and-focus.md) |
| **组件库与 Storybook 手册** | 11 张图谱、原生 `canvas_svg` 协议、企业母版 `Theme Pack` | [ppt-storybook.md](skills/how-to-report/references/ppt-storybook.md) |
| **架构能力基线** | 工程实现边界、子系统能力矩阵与回归门禁 | [docs/architecture-baseline.md](docs/architecture-baseline.md) |

### 本地开发与打包校验

修改 `skill-src/` 后，统一运行打包与一致性校验（勿手改 `skills/` 与 `business-discovery/`）：

```bash
python -X utf8 tools/package_skills.py build
python -X utf8 tools/package_skills.py check
python -X utf8 tools/package_skills.py export-bd
python -X utf8 tools/package_skills.py check-bd
```
