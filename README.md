<div align="center">

# How-to-Report

**让 AI 先理清汇报逻辑，再交付能在 PowerPoint 里直接改的高管级 PPT**

[快速上手](#快速上手) · [ppt-engine 引擎](#ppt-engine-原画级原生矢量引擎) · [能画什么](#能画什么) · [核心差异](#核心差异) · [包含的三个 Skill](#包含的三个-skill) · [授权协议](#授权协议)

</div>

---

## 它解决什么问题？

用普通 AI 做汇报 PPT，常见三个痛点：**满屏文字墙像说明文**、**三四个模板轮换强行砍内容**、**导出图片或错位框无法二次编辑**。

**How-to-Report（HTR）** 是一套可直接接入 AI 编程/办公助手（Claude Code、Codex、Antigravity、Cursor 等）的 Skill 套件，把做汇报拆成三件扎实的事：

1. **先想清楚，再动笔**：先从零散材料里找出核心矛盾、正反权衡和待拍板事项，写出一份书面议论体《汇报方案.md》；缺的数据如实标明，不编数、不写空话。
2. **内容决定图型，而不是内容迁就模板**：内置 **76 个活跃积木**（含 **55 种弹性拓扑** + **4 类原画/插画编排积木**）、**68 种 FT 量化图表**、**25 套整页骨架模板**、**24 套正交视觉皮肤** 与 **82 枚语义图标**（含数据库、防火墙、负载均衡、API 网关、外部应用、容器、消息队列、缓存等 IT 架构专用图标）；需要时可直接套用公司自己的 `.pptx` 母版，也可以绑定本地 Excel / CSV 一键更新数据。
3. **100% 原生可编辑 + 独立验收**：引擎自动测字排布，防止重叠、溢出与中文孤字换行，导出为 PowerPoint 原生形状与表格；交付前由独立上下文盲读成图复核，避免 AI 自卖自夸。

---

## 快速上手

### 第一步：克隆仓库并安装运行依赖

```bash
git clone https://github.com/River-Singer/How-to-Report.git
pip install -r How-to-Report/skills/how-to-report/runtime/ppt-engine/requirements.txt
```

### 第二步：把任务交给你的 AI 助手

直接复制下面这段话发给支持本地文件的 AI 助手（替换方括号里的内容即可）：

```text
请先读取 [仓库路径]/skills/how-to-report/SKILL.md，再根据 [材料路径] 制作一份汇报 PPT：
- 汇报对象：[给谁看，例如：管理层 / 评审会 / 客户]
- 汇报目的：[希望对方看完做出什么决定或理解什么结论]
- 公司模板：[可选，本地公司 .pptx 母版路径]
- 输出目录：[仓库外的任意可写目录]

请先给出《汇报方案.md》确认逻辑与页数，再生成原生可编辑 PPTX 并完成成图检查与独立审计。
```

> **提示**：你不需要记忆任何命令。AI 读取 `SKILL.md` 后会自动完成思路梳理、选图排版、测字检查、导出 `.pptx` 与渲染预览图。

---

## ppt-engine 原画级原生矢量引擎

市面上大多数 AI PPT 工具把复杂图形压成不可编辑的位图，或只拼几个基础矩形。HTR 内置的 **`ppt-engine`** 打通了从数学参数曲线 / AI 线稿到 **PowerPoint 纯原生 DrawingML（`<a:cubicBezTo>` + `<a:lnTo>` + `<p:grpSp>` + 旋转 `<p:txBody>`）** 的完整编译管线——**0 张位图（`<p:pic> == 0`），PowerPoint 另存重开逐像素零漂移（`MAE = 0.00000` / `Max Diff = 0`）**：

- **纯 Python 标准库曲线与骨架管线（`presentation_curve_fit.py`）**：内置亚像素 Marching Squares 等值线、孔洞嵌套树（无需 PowerPoint 不支持的 `evenodd`）、Zhang-Suen 骨架细化 + 交叉口顺向续接开放曲线分解、Taubin 非收缩光顺、多尺度角点与 Philip Schneider 最小二乘三次贝塞尔拟合；AI 可按需编写简短 Python 脚本动态合成任意解析曲线与透明开放线稿，无需在文档里硬写固定图形模板。
- **语义分层 DAG 与混合旋转文本框（`presentation_layered_polygons.py` + `canvas_svg`）**：自动求解层内包含与显式遮挡拓扑序、锐角限幅接缝防漏白（`apply_seam_bleed`）；支持 `kind="text"` 原生旋转文本框（透传精确角度 `rot`、`letter-spacing` 字距与选择窗格名称），以及 `preserve_layer_groups`（保留嵌套命名图层组）与 `ungroup_root`（拆除外组框直接铺上幻灯片画布）双输出模式。

### 实证一：原创钢笔线稿 → 1,257 条 100% 透明开放三次贝塞尔曲线（0 白色遮罩、0 位图）

> **可下载 PPT 原件**：[`HTR_Original_Ink_Open_Curves.pptx`](examples/ppt-engine-native-vector/HTR_Original_Ink_Open_Curves.pptx)（337 KB · 3 页 · `1,257` 条 `<a:noFill/>` 开放曲线 · `1,707` 条 `<a:cubicBezTo>` · `<p:pic> == 0`） · **复现脚本**：[`build_ink_open_curves.py`](examples/ppt-engine-native-vector/build_ink_open_curves.py)

<table>
  <tr>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/crane-ink-slide-01.png" alt="第 1 页：1257 条透明开放贝塞尔曲线直接上画布" />
      <br /><sub><b>第 1 页：直接上画布（<code>ungroup_root=True</code>）</b><br />1,257 条透明开放贝塞尔曲线，无外层大组框，单根可拖动改色</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/crane-ink-slide-02.png" alt="第 2 页：宣纸底板验证 100% 透明与 5 个语义图层组" />
      <br /><sub><b>第 2 页：宣纸米底透明度实证</b><br />5 个命名 <code>&lt;p:grpSp&gt;</code> 语义图层组，零白色遮罩贴片</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/crane-ink-slide-03.png" alt="第 3 页：按丹顶鹤头颈、羽翼、松枝、祥云语义分色" />
      <br /><sub><b>第 3 页：按主体语义分色</b><br />鹤首/羽翼/松针/祥云分区着色，保留真实笔锋粗细变化</sub>
    </td>
  </tr>
  <tr>
    <td colspan="3">
      <img src="examples/ppt-engine-native-vector/previews/crane-ink-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选 1257 条透明开放贝塞尔曲线与左侧 3 页缩略图" />
      <br /><sub><b>Microsoft PowerPoint 16.0 实机实证</b>：左侧 3 页缩略图栏 + 第 1 页按 <code>Ctrl+A</code> 全选，1,257 条透明开放贝塞尔曲线逐根点亮控制柄（非图片、非组合黑块）</sub>
    </td>
  </tr>
</table>

### 实证二：纯程序化参数几何 + 原生旋转文本框（48 KB · 零位图描摹）

> **可下载 PPT 原件**：[`HTR_Procedural_Aerospace_Vector.pptx`](examples/ppt-engine-native-vector/HTR_Procedural_Aerospace_Vector.pptx)（48 KB · 3 页 · 9 语义图层 · 118 原生对象 · 含 3 个原生旋转文本框 · `<p:pic> == 0`） · **零依赖复现脚本**：[`build_procedural_aerospace.py`](examples/ppt-engine-native-vector/build_procedural_aerospace.py)

<table>
  <tr>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/aerospace-slide-01.png" alt="HTR-V1 纯程序化参数几何成品页" />
      <br /><sub><b>第 1 页：9 层语义堆叠成品（48 KB）</b><br />5 支抛物面喷管、钛合金格栅舵、折叠着陆腿、尾焰马赫环与 3 个旋转文本框（<code>HTR-V1</code> / <code>STAGE-1</code> / <code>ORBITAL</code>）</sub>
    </td>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/aerospace-slide-03.png" alt="HTR-V1 8 层分体爆炸装配图" />
      <br /><sub><b>第 3 页：8 层分体爆炸装配图</b><br />所有机械部件独立完整建模，拆分后无锯齿拼图碎块，文字随级间段同步跟随</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2">
      <img src="examples/ppt-engine-native-vector/previews/aerospace-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选 HTR-V1 118 个机械零件与旋转文本框" />
      <br /><sub><b>Microsoft PowerPoint 16.0 实机实证</b>：第 2 页按 <code>Ctrl+A</code> 全选全部 118 个零件与旋转文本框，顶部工具栏直接激活 <code>Bahnschrift</code> 原生字体与「绘图工具 / 形状格式」（双击文字即可改字）</sub>
    </td>
  </tr>
</table>

> 更多原理与本地复现说明见 [`examples/ppt-engine-native-vector/README.md`](examples/ppt-engine-native-vector/README.md) 与 [`svg-asset-pipeline.md`](skills/how-to-report/references/svg-asset-pipeline.md)。

---

## 能画什么

仓库随附 11 张视觉图谱与统一资产注册表（169 类注册视觉资产），所有图形、连线、图标与数据图表导出到 PowerPoint 后均支持直接选中和修改（AI 手画高阶 SVG 原画走 OOXML 双流无损 `<asvg:svgBlip>` + 高分兼容图）：

<table>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/05-argument-diagram-blocks.png" alt="流程、时序、泳道与归因图谱" />
      <br /><sub><b>流程、时序、泳道、BPMN 网关与因果归因</b>（支持跨部门多轨与自动避障连线）</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/07-roadmap-value-blocks.png" alt="矩阵、对比、辩论与决策图谱" />
      <br /><sub><b>对比矩阵、RACI 分工、现状/目标辩论与分级拍板卡</b></sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/08-ft-charts-compare-rank.png" alt="68 种量化图表图谱" />
      <br /><sub><b>全量 68 种 FT 量化图表</b>（含瀑布桥、马赛克、桑基流、散点回归与差异标注）</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/11-semantic-icons-gallery.png" alt="82 枚语义矢量图标图谱" />
      <br /><sub><b>82 枚原生矢量图标</b>（含 IT/网络部署架构专用图标，支持中英文名称直接调用，导出后可自由换色）</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看：离线浏览全部组件与进阶 CLI 命令（可选）</b></summary>

```bash
# 导出离线交互式组件浏览器（打开目录内 index.html 即可预览全部积木与图表）
python -B skills/how-to-report/scripts/report_engine.py storybook-export --output /abs/work/storybook

# 按汇报意图推荐最贴切的图型与皮肤
python -B skills/how-to-report/scripts/report_engine.py route --intent "对比三套方案的成本与风险并给拍板建议"

# 按需检索积木 / 图表 / 模板 / 皮肤 / 图标
python -B skills/how-to-report/scripts/report_engine.py discover --styles
python -B skills/how-to-report/scripts/report_engine.py discover --templates

# 抽取公司 PPTX 母版为可复用企业主题包
python -B skills/how-to-report/scripts/report_engine.py draft --extract-theme /abs/corp.pptx --output /abs/work/theme-pack

# 预检排版溢出与文案规范，然后编译原生 PPTX 并渲染 PNG
python -B skills/how-to-report/scripts/report_engine.py measure --input /abs/work/author.json
python -B skills/how-to-report/scripts/report_engine.py build --for-audience --geometry-policy computed \
  --input /abs/work/author.json --output /abs/work/built --pptx /abs/work/report.pptx --render-pngs
```

</details>

---

## 核心差异

| 维度 | 普通 AI PPT 工具 | How-to-Report |
|---|---|---|
| **内容质量** | 罗列事实、堆砌套话，缺核心判断 | 先厘清主要矛盾与取舍，形成论证清晰、可直接拍板的书面方案 |
| **版式与图型** | 固定模板来回换，内容超格就删减 | 按表达逻辑匹配 76 积木、25 整页模板与 68 图表，复杂流程直接画全 |
| **可编辑性** | 整页图片或硬编码坐标，改字即乱 | 引擎自动测字排布，导出 100% 原生 PowerPoint 形状、表格与矢量图 |
| **质量把关** | 生成即结束，缺少复核 | 机器预检溢出/字号/语态 + 独立上下文盲读成图审计 |

---

## 包含的三个 Skill

仓库采用单一源码构建为三个独立的开箱 Skill 包，可整套使用，也可按需单装：

| Skill 包 | 适用场景 | 入口 |
|---|---|---|
| **How-to-Report** | 从零散材料到《汇报方案.md》和原生可编辑 PPTX 的完整流程 | [skills/how-to-report/SKILL.md](skills/how-to-report/SKILL.md) |
| **Business Discovery** | 只需理清业务问题、核对事实与决策分岔，暂不做 PPT | [business-discovery/SKILL.md](business-discovery/SKILL.md) |
| **Report Audit** | 对任意已有汇报稿或 PPTX 做独立盲读审查与成图验收 | [skills/report-audit/SKILL.md](skills/report-audit/SKILL.md) |

延伸规范与手册：[汇报材料通用规范](skills/how-to-report/references/report-standard.md) · [图示选型与主次焦点](skills/how-to-report/references/diagram-logic-and-focus.md) · [组件库与 Storybook](skills/how-to-report/references/ppt-storybook.md) · [架构基线](docs/architecture-baseline.md)

<details>
<summary><b>开发者构建与校验说明</b></summary>

所有源码维护在 `skill-src/` 下，请勿直接手改 `skills/` 与 `business-discovery/`；修改后运行：

```bash
python -X utf8 tools/package_skills.py build
python -X utf8 tools/package_skills.py check
python -X utf8 tools/package_skills.py export-bd
python -X utf8 tools/package_skills.py check-bd
```

</details>

---

## 授权协议

本项目采用 **How-to-Report Non-Commercial Source-Available License v1.0**（非商业源码可用协议），完整条款见 [LICENSE](LICENSE)：

- **非商业免费使用**：个人学习、学术研究、非商业评估可免费下载、运行与修改本项目，须保留版权声明、本协议及 [第三方组件声明](skills/how-to-report/THIRD_PARTY_NOTICES.md)。
- **商业用途须获书面授权**：任何商业用途（包括但不限于营利性企业内部生产使用、商业咨询与对外交付、集成至商业软件 / SaaS / API / AI Agent 平台、付费培训或二次商业分发）均须事先获得著作权人书面授权。
- **商务沟通与商业授权联系**：[allenxujianyang@outlook.com](mailto:allenxujianyang@outlook.com)
