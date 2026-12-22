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

- **纯 Python 标准库曲线与骨架管线（`presentation_curve_fit.py`）**：内置亚像素 Marching Squares 等值线、孔洞嵌套树（无需 PowerPoint 不支持的 `evenodd`）、Zhang-Suen 骨架细化 + 交叉口顺向续接开放曲线分解、Taubin 非收缩光顺、多尺度角点、Philip Schneider 最小二乘三次贝塞尔拟合与 **κ-Curves（Yan et al., SIGGRAPH 2017，$G^2$ 曲率极值精确插值并无损升阶为原生 `<a:cubicBezTo>`）**；该能力同步赋能弹性图示（如 `milestone_wave` `curve_mode="kappa"`）与无锁定企业母版时的**场景化自定义皮肤（`brief.custom_skin` + 必做场景样式调研，如财经研报 0.5pt 细表线与高辨识图表）**，AI 亦可按需编写简短 Python 脚本动态合成任意解析曲线与透明开放线稿。
- **语义分层 DAG 与混合旋转文本框（`presentation_layered_polygons.py` + `canvas_svg`）**：自动求解层内包含与显式遮挡拓扑序、锐角限幅接缝防漏白（`apply_seam_bleed`）；支持 `kind="text"` 原生旋转文本框（透传精确角度 `rot`、`letter-spacing` 字距与选择窗格名称），以及 `preserve_layer_groups`（保留嵌套命名图层组）与 `ungroup_root`（拆除外组框直接铺上幻灯片画布）双输出模式。

### 实证一：红魔姐妹三档递进强度压测（线稿 → 平涂赛璐璐 → 透视/投影/原生渐变复杂原画）

以东方 Project 角色 **蕾米莉亚·斯卡雷特 & 芙兰朵露·斯卡雷特** 同人二次创作（仅作非商业技术验证）构建三级梯度压测，全部经 `ppt-engine` 编译为 **0 张位图（`<p:pic> == 0`）** 的纯原生 PowerPoint DrawingML 形状，实机 Microsoft PowerPoint 16.0 另存重开全 9 页 **`MAE = 0.00000` / `Max Diff = 0`** · **通用复现脚本**：[`build_scarlet_3tier.py`](examples/ppt-engine-native-vector/build_scarlet_3tier.py)

| 压测档位 | 原生 PPTX 原件 | 体积 | 核心 DrawingML 指标（第 1 页） | 实机视觉与工程边界结论 |
|---|---|---|---|---|
| **强度一 · 纯线稿** | [`Scarlet_Sisters_01_LineArt_OpenCurves.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_01_LineArt_OpenCurves.pptx) | 289 KB | `1,027` 条 `<a:noFill/>` 开放曲线 · `1,579` 条 `<a:cubicBezTo>` · `<p:pic> == 0` | 蕾丝褶皱、发丝、羽翼与晶石几乎无损还原；100% 真透明，零白色遮罩贴片，支持单根拖动与分区改色 |
| **强度二 · 平涂插画**（无透视/无渐变） | [`Scarlet_Sisters_02_FlatCel_Vector.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_02_FlatCel_Vector.pptx) | 815 KB | `796` 块接缝外扩实色填色 + `739` 条透明描边线稿 · `5,952` 条 `<a:cubicBezTo>` · `<p:pic> == 0` | 严格按赛璐璐「色块底涂 + 开放线稿叠层」分层建模，无接缝漏白，眼部高光与七彩晶翼锐利，与参考图 `PSNR = 18.97 dB` |
| **强度三 · 复杂原画**（透视/投影/渐变） | [`Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx) | 1.98 MB | `2,111` 个原生形状 · **`185` 个原生线性 `<a:gradFill>`** + **`10` 个零硬边径向光晕** · `14,360` 条 `<a:cubicBezTo>` · `<p:pic> == 0` | 残差驱动由粗到细矢量绘画金字塔：`PSNR = 20.30 dB`（`MAE = 13.35`）；哥特拱廊透视、棋盘格反光、血月光晕与神枪火焰表现突出；**真实能力边界**：在单页 ~2,100 形状预算下，广角人物约 `8 px` 级眼部微细节与柔和体积雾呈厚涂矢量海报质感，特写级人脸精修需分区域单独建模 |

<table>
  <tr>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-slide-01.png" alt="强度一·纯线稿：1027条透明开放三次贝塞尔曲线直接上画布" />
      <br /><sub><b>强度一 · 纯线稿（第 1 页）</b><br /><code>1,027</code> 条透明开放 <code>&lt;a:cubicBezTo&gt;</code> 曲线，<code>ungroup_root=True</code> 逐根可改色</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-slide-01.png" alt="强度二·平涂赛璐璐插画：796色块与739透明线稿分层叠加" />
      <br /><sub><b>强度二 · 平涂赛璐璐插画（第 1 页）</b><br /><code>796</code> 块防漏白贝塞尔填色 + <code>739</code> 条透明开放描边，0 位图</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-slide-01.png" alt="强度三·复杂原画：透视、投影与185个PowerPoint原生线性渐变及10个径向光晕" />
      <br /><sub><b>强度三 · 透视/投影/渐变原画（第 1 页）</b><br /><code>185</code> 个原生 <code>&lt;a:gradFill&gt;</code> + <code>10</code> 个零硬边径向光晕，<code>14,360</code> 贝塞尔段</sub>
    </td>
  </tr>
  <tr>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-slide-02.png" alt="强度一第2页：暖色底板验证100%真透明零白色遮罩" />
      <br /><sub><b>强度一 · 真透明实证（第 2 页）</b><br />置于暖色宣纸卡上，0 白色遮罩贴片</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-slide-03.png" alt="强度二第3页：赛璐璐色块层与透明线稿层分层拆解" />
      <br /><sub><b>强度二 · 赛璐璐分层拆解（第 3 页）</b><br />左：<code>796</code> 纯色块底涂 · 右：<code>739</code> 透明开放线稿</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-slide-03.png" alt="强度三第3页：由粗到细原生渐变金字塔分层拆解" />
      <br /><sub><b>强度三 · 原生渐变金字塔拆解（第 3 页）</b><br />左：<code>L01</code> 421 块渐变底涂 · 右：<code>+L02</code> 1,141 块中景光影</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看：Microsoft PowerPoint 16.0 三档全选（Ctrl+A）实机编辑态截图与强度一分色页</b></summary>

<table>
  <tr>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选强度一 1031 条开放曲线" />
      <br /><sub><b>强度一 · PowerPoint 16.0 实机 <code>Ctrl+A</code></b>：1,027 条开放曲线逐根点亮控制柄</sub>
    </td>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-slide-03.png" alt="强度一第3页：按角色与羽翼部件独立改色" />
      <br /><sub><b>强度一 · 按角色与部件分色（第 3 页）</b>：逐根独立可改色</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选强度二 1535 个赛璐璐矢量形状" />
      <br /><sub><b>强度二 · PowerPoint 16.0 实机 <code>Ctrl+A</code></b>：1,535 个色块与描边线直接铺上画布</sub>
    </td>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选强度三 2111 个原生渐变与光晕形状" />
      <br /><sub><b>强度三 · PowerPoint 16.0 实机 <code>Ctrl+A</code></b>：2,111 个原生渐变/曲线/光晕形状全部原生可选可改</sub>
    </td>
  </tr>
</table>

</details>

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

仓库采用单一源码（`skill-src/`）构建为三个自包含的开箱 Skill 包，可单装，也可整套配合使用（**建议将 `how-to-report` 与 `report-audit` 同时安装**，以启用完整干净上下文独立审计闭环；若仅单装 `how-to-report`，须在交付说明中标明未执行独立审计）：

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
