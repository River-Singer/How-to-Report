<div align="center">

# How-to-Report

**面向 Claude Code / Codex / Cursor / Antigravity 的 AI 汇报与 PPT Skill 套件**

*先想清楚汇报逻辑，再生成 100% 原生可编辑 PowerPoint（DrawingML），并经干净上下文独立盲审*

<p>
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<p>
  <img src="https://img.shields.io/badge/%E7%89%88%E6%9C%AC-v1.0.0-0F4C81" alt="Release v1.0.0" />
  <a href="https://github.com/River-Singer/How-to-Report/actions/workflows/ci.yml"><img src="https://github.com/River-Singer/How-to-Report/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/PowerPoint-100%25%20%E5%8E%9F%E7%94%9F%20DrawingML-0F4C81" alt="100% 原生 DrawingML" />
  <img src="https://img.shields.io/badge/%E4%BD%8D%E5%9B%BE%E6%95%B0-%3Cp%3Apic%3E%20%3D%3D%200-15803D" alt="0 张位图" />
  <img src="https://img.shields.io/badge/%E8%AE%A1%E7%AE%97%E9%97%A8%E7%A6%81-18%2F18%20PASS-15803D" alt="18/18 计算门禁通过" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB" alt="Python 3.10+" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/%E6%8E%88%E6%9D%83-%E9%9D%9E%E5%95%86%E4%B8%9A%E5%8D%8F%E8%AE%AE%20v1.0-6B7280" alt="授权协议" /></a>
</p>

[为什么做 HTR](#为什么已有的-ai-ppt-工具做不出你要的东西) · [10 秒实测](#10-秒本地验证一条命令导出-100-原生-drawingml) · [高管实机样例](#实机高管汇报成品中英双语) · [独立盲审机制](#干净上下文三尺度独立盲审) · [原生矢量引擎](#ppt-engine-原画级原生矢量引擎) · [定位对比](#核心定位对比) · [快速上手](#接入你的-ai-助手快速上手) · [授权协议](#授权协议)

<br />

<img src="docs/images/showcase/native-editable-demo-zh.gif" alt="Microsoft PowerPoint 16.0 实机 Ctrl+A 全选实证：118 个程序化零件、可双击改字的旋转文本框与 1,027 条透明开放三次贝塞尔曲线" width="920" />

<sub><b>Microsoft PowerPoint 16.0 实机截屏</b> —— 全稿 0 张位图（<code>&lt;p:pic&gt; == 0</code>），每条曲线、图层、图表柱与旋转文本框均原生可选、可拖动、可改色改字（另存重开 <code>MAE = 0.00000</code>）。</sub>

</div>

---

## 为什么已有的 AI PPT 工具做不出你要的东西？

用常规 AI 工具做真正能上会的汇报 PPT，几乎都会撞上同一堵墙：

1. **导出的是“看得见改不动”的图片或错位框** —— 复杂架构图、流程图一导出就压成 PNG 位图或碎片框，领导让你改两个字、调一个色，只能推倒重画。
2. **模板反过来绑架内容** —— 三四个固定版式轮流套，业务里真正要讲清的因果分岔、成本拆账与多方案权衡，不是被硬砍，就是挤成满屏文字墙。
3. **编造数据还自卖自夸** —— 同一个模型既当作者又当裁判，算错基数、图表推不出标题结论，也能给自己打“通过”。

**How-to-Report（HTR）** 是一套可直接接入 **Claude Code、Codex、Cursor、Antigravity** 等 AI 助手的 Skill 套件，底层自带纯 Python 计算排版与 OOXML DrawingML 编译引擎（**`ppt-engine`**），把做汇报拆成三个可验证的硬环节：

- **1. 逻辑先行，先出书面方案**：先从零散文档、会议纪要与 Excel/CSV 中提炼核心矛盾、正反权衡与分信任等级事实账本（`L1–L4`），产出书面议论体《汇报方案.md》；缺数如实标明，不编数、不套话。
- **2. 内容决定图型，中英双语与企业母版自适应**：内置 **92 个活跃积木**（含 **66 种弹性拓扑** + **3 类高管版面原语** `section_band`/`structured_list_card`/`paired_evidence_card` + **5 类原生曲线 / 分层多边形 / 数字树视线引导积木** + **3 类原生操作手册积木** + **2 类一等实景图证积木**）、**68 种 FT 量化图表**、**25 套整页骨架模板**、**24 套正交视觉皮肤** 与 **82 枚语义图标**；自动测字防溢出，支持中英双语版式与字体自适应，可直接抽取公司自有 `.pptx` 母版为本地 Theme Pack，并绑定本地 Excel / CSV 一键刷新数据。
- **3. 100% 原生可编辑 + 干净上下文独立盲审**：导出纯原生 PowerPoint 形状、表格与图表（`<p:pic> == 0`）；交付前强制派发**独立干净上下文审计员**盲读成稿，按阅读动线逐页验算论证闭环（`scanpath_deduction`），并由 SHA-256 哈希绑定脚本硬阻断虚报与跳过。

### `v1.0.0` 正式版里程碑亮点

- **核心引擎提速约 10 倍（`0.0 ULP` 位级等价）**：面向全量 `1,114,112` 个 Unicode 码点实证零误差的 ASCII/CJK 测宽快路径与 LRU 缓存，将热态 `measure --compact`（`6.70s → 0.68s`，**9.9×**）、`doctor`（`8.18s → 0.76s`，**10.8×**）与 `build`（`15.41s → 3.00s`，**5.1×**）全面提速。
- **零寻路编译器 + 咨询建言模式（`report_type: "advisory"`）**：一步 `inspect-inputs` / 批量 `schema` / 离线 `geojson-svg` / `bd_cli.py compile` 彻底消灭模型翻源码慢查询；新增德勤/麦肯锡/BCG 级 **咨询建言模式**，原生支持 `external_benchmark` 与 `policy_mandate` 双锚点台账、目标运行模式（TOM）与三阶段路线图。
- **18 项计算程序门禁 + `ub-mode` 全票通过**：遵循“先定标准再跑测试”铁律，通过全部 16 维计算程序测试与 Uncle Bob `ub-mode` 质量门禁（行覆盖率 `99.26%`、AST 变异杀死率 `86.36%`、`CRAP < 10` 达标率 `90.91%`、AST DRY 相似度 `0.0508`、全码点差分 `0` 偏差）。
- **5 大汇报目标全脉络跨模型实测通关（32 页 · 1,687 个原生形状 · COM `0` 溢出）**：在脱敏隔离云端环境以独立模型（GLM-5.4）走通 `decision`（英文/中文）、`diagnosis`（中文）、`governance`（中文）、`advisory`（中文）全部 5 目标「写作 → 真盲读独立审计 → 外科手术修订」全链路，PowerPoint 16.0 实机 COM 导出全数 `0` 溢出、`0` 出界。

---

## 10 秒本地验证：一条命令导出 100% 原生 DrawingML

不用轻信任何宣传截图。复制下面三条命令，本地 2 秒生成一份 **48 KB、3 页、9 语义图层、0 位图** 的纯原生 `.pptx`：

```bash
git clone https://github.com/River-Singer/How-to-Report.git
pip install -r How-to-Report/skills/how-to-report/runtime/ppt-engine/requirements.txt
python How-to-Report/examples/ppt-engine-native-vector/build_procedural_aerospace.py \
  --out-dir ./demo-out --work-dir ./demo-work
```

用 Microsoft PowerPoint 或 WPS 打开 `./demo-out/HTR_Procedural_Aerospace_Vector.pptx`：
- 在第 2 页按 **`Ctrl+A`** —— 全部 **118 个航天器零件** 逐个点亮控制柄（含 `334` 个原生 `<a:custGeom>` 矢量形状，XML 中 `<p:pic> == 0`）。
- 双击 **`HTR-V1` / `STAGE-1` / `ORBITAL`** —— 它们是带精确倾角的原生旋转文本框（`Bahnschrift`），可以直接改字。
- 翻到第 3 页 —— 8 个语义图层完整拆解为分体爆炸装配图，零锯齿拼图碎块。

---

## 实机高管汇报成品（中英双语）

以下 4 页均由 AI 助手读取脱敏合成业务数据后，经 HTR **v0.50.0** 端到端自动生成，并在本机 **Microsoft PowerPoint 16.0** 导出实机成图。页内所有瀑布桥柱、$G^2$ κ-Curve 引导曲线、KPI 卡片与正文框均为 100% 原生可编辑对象：

<table>
  <tr>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-gaze-flow.png" alt="中文认知视线流（ui.kappa_flow_track）：四步用户跃迁直指卡点" />
      <br /><sub><b>认知视线引导（<code>ui.kappa_flow_track</code>）</b><br />原生 <i>G</i>² κ-Curve 曲线平滑牵引视线，红色高亮直指 03 首单成交卡点</sub>
    </td>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-gaze-funnel.png" alt="中文汇聚漏斗弧（ui.convergent_funnel_arc）：三大痛点汇聚平台并输出两项量化收益" />
      <br /><sub><b>汇聚策略图（<code>ui.convergent_funnel_arc</code>）</b><br />三条平滑原生弧线将痛点汇聚至中枢平台，右侧直接承接两项量化结果</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-waterfall.png" alt="中文高管瀑布桥图与单席测算栏（HTR v0.50.0 实机生成）" />
      <br /><sub><b>中文平实议论版（<code>微软雅黑</code> · <code>zh-CN</code>）</b><br />人话标签 5 步 IBCS 瀑布桥 + 右侧单席账拆解 + 底部前瞻备查边界声明</sub>
    </td>
    <td width="50%">
      <img src="docs/images/showcase/exec-en-waterfall.png" alt="英文高管版瀑布桥与资金逻辑页（HTR v0.50.0 实机生成）" />
      <br /><sub><b>英文高管自适应版（<code>Arial</code> · <code>en-US</code>）</b><br />自动切换英文单焦点版式、英文数据标注与 14pt 正文/副标题基线</sub>
    </td>
  </tr>
</table>

---

## 干净上下文三尺度独立盲审

普通 AI 汇报最大的隐性风险是**“自证循环”**：写稿模型自带上帝视角，脑补了页面上根本没写清的逻辑跳跃，还自己给自己签字放行。HTR 将“独立验收”做成了可验证的工程门禁：

```mermaid
flowchart LR
    A["写作 Agent<br/>(how-to-report)"] -->|1. 输出原生 PPTX + 锁定清单| B["audit-checklist.json<br/>SHA-256 绑定<br/>（禁止作者自填 pass）"]
    B -->|2. 盲审隔离交接<br/>不传作者内部方案草稿| C["干净上下文审计员<br/>(report-audit)"]
    C -->|"3. inspect-brief → scaffold → fill<br/>宏观 · 中观视线推演 · 微观"| D["audit-results.json<br/>三方 SHA-256 绑定<br/>清单 + 原稿 + PPTX"]
    D --> E{"audit_checklist.py<br/>verify 门禁"}
    E -->|"哈希不符 / 漏查 /<br/>视线推演断链"| F["硬阻断交付<br/>必须退回修订"]
    E -->|"全项验真通过"| G["准予交付"]
```

- **宏观尺度（叙事与受众）**：不看作者草稿，仅凭最终页面能否完整还原汇报目标、受众关切与非决策/决策边界？
- **中观尺度（`scanpath_deduction` 视线推演硬闸门）**：严格按听众自然阅读顺序（左上 → 右上 → 下方证据区）逐跳推演——上行 KPI 结论能否由下行图表严格推出？一旦出现“上行说单席省 900 元，下行只放无关总数图且缺分母/换算口径”的断链，审计员标为 `deductive_closure: "broken"`，`verify` 脚本**强制阻断放行**。
- **微观尺度（事实、载体与版面）**：逐项核验 `L1–L4` 来源账本与口径、防载体误用（如把纯财务加减硬塞进流程卡片），以及溢出、遮挡与字号底线。

---

## 核心定位对比

| 维度 | 网页端 AI PPT 工具<br><sub>（Gamma / Tome / Canva AI 等）</sub> | 代码/Markdown 幻灯片<br><sub>（Marp / Slidev / 手写 `python-pptx`）</sub> | **How-to-Report（HTR）**<br><sub>（Agent Skill + 原生 DrawingML 引擎）</sub> |
|---|---|---|---|
| **起点与方法论** | 一句话直接生页，易空话堆砌 | 需人工提前整理文案与排版 | **先出逻辑方案《汇报方案.md》与 `L1–L4` 事实账本** |
| **PowerPoint 可编辑性** | 导出 `.pptx` 常压成图片或文本框错位 | 偏 HTML 演示，或硬编码坐标改字即乱 | **100% 原生 DrawingML（`<p:pic> == 0`，另存重开 `MAE = 0.00000`）** |
| **视觉与图表能力** | 固定模板卡片 + 基础统计图 | 偏技术分享与代码展示 | **83 积木 · 68 FT 图表 · 25 模板 · 24 皮肤 · κ-Curve 原生矢量引擎** |
| **企业母版与数据联动** | 偏公版网页主题，改数靠手贴 | 需手写 CSS 或定制脚本 | **抽取公司自有 `.pptx` 母版为 Theme Pack + 绑定 Excel/CSV 一键刷新** |
| **质量把关机制** | 生成即结束，无校验闭环 | 全靠人工肉眼兜底 | **确定性 `measure`/`doctor` + SHA-256 干净上下文三尺度盲审** |
| **最适合谁** | 快速出网页版展示初稿 | 开发者技术分享 / 直播演示 | **需要“先想清楚，再交付能在 PowerPoint 直接精修的高管级汇报”** |

---

## `ppt-engine` 原画级原生矢量引擎

为检验 `ppt-engine` 的底层极限，我们将数学参数曲线与 AI 线稿/插画编译为纯原生 PowerPoint DrawingML（`<a:cubicBezTo>` + `<a:lnTo>` + `<a:gradFill>` + `<p:grpSp>` + 旋转 `<p:txBody>`）——**0 张位图（`<p:pic> == 0`），Microsoft PowerPoint 16.0 另存重开逐像素误差 `MAE = 0.00000` / `Max Diff = 0`**：

- **纯 Python 标准库曲线与骨架管线（`presentation_curve_fit.py`）**：内置亚像素 Marching Squares 等值线、孔洞嵌套树（不依赖 PowerPoint 不支持的 `evenodd`）、Zhang-Suen 骨架细化 + 交叉口顺向续接开放曲线分解、Taubin 非收缩光顺、Philip Schneider 最小二乘三次贝塞尔拟合与 **κ-Curves（Yan et al., SIGGRAPH 2017，$G^2$ 曲率极值精确插值并无损升阶为原生 `<a:cubicBezTo>`）**；该能力同步赋能弹性图示与场景化自定义皮肤（`brief.custom_skin`）。
- **语义分层 DAG 与原生旋转文本框（`presentation_layered_polygons.py`）**：自动求解层内包含与显式遮挡拓扑序、锐角限幅接缝防漏白（`apply_seam_bleed`）；支持 `kind="text"` 原生旋转文本框，以及 `preserve_layer_groups`（保留命名图层组）与 `ungroup_root`（直接铺上画布逐件编辑）双模式。

### 实证一：红魔姐妹三档递进强度压测（线稿 → 平涂赛璐璐 → 透视/投影/原生渐变原画）

以东方 Project 角色 **蕾米莉亚·斯卡雷特 & 芙兰朵露·斯卡雷特** 同人二次创作（仅作非商业技术验证）构建三级梯度压测，全部输出 **0 位图（`<p:pic> == 0`）** 纯原生 DrawingML，PowerPoint 16.0 另存重开全 9 页 **`MAE = 0.00000`**。通用复现脚本：[`build_scarlet_3tier.py`](examples/ppt-engine-native-vector/build_scarlet_3tier.py)。

| 压测档位 | 原生 PPTX 原件 | 体积 | 核心 DrawingML 指标（第 1 页） | 实机视觉与诚实能力边界 |
|---|---|---|---|---|
| **强度一 · 纯线稿** | [`Scarlet_Sisters_01_LineArt_OpenCurves.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_01_LineArt_OpenCurves.pptx) | 289 KB | `1,027` 条 `<a:noFill/>` 开放曲线 · `1,579` 条 `<a:cubicBezTo>` · `<p:pic> == 0` | 蕾丝褶皱、发丝与晶翼几乎无损还原；100% 真透明，零白色遮罩贴片，支持单根拖动与分区改色 |
| **强度二 · 平涂插画** | [`Scarlet_Sisters_02_FlatCel_Vector.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_02_FlatCel_Vector.pptx) | 815 KB | `796` 块防漏白填色 + `739` 条透明描边线稿 · `5,952` 条 `<a:cubicBezTo>` · `<p:pic> == 0` | 严格按赛璐璐「色块底涂 + 开放线稿叠层」分层建模，无接缝漏白，`PSNR = 18.97 dB` |
| **强度三 · 复杂原画** | [`Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx) | 1.98 MB | `2,111` 个原生形状 · **`185` 个原生线性 `<a:gradFill>`** + **`10` 个径向光晕** · `14,360` `<a:cubicBezTo>` | 残差驱动由粗到细矢量绘画金字塔（`PSNR = 20.30 dB`）；透视与光影还原度高。**真实边界**：在单页 ~2,100 形状预算下，广角约 `8 px` 眼部微细节与柔和体积雾呈厚涂矢量海报质感 |

<table>
  <tr>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-slide-01.png" alt="强度一·纯线稿：1027条透明开放三次贝塞尔曲线直接上画布" />
      <br /><sub><b>强度一 · 纯线稿（第 1 页）</b><br /><code>1,027</code> 条透明开放 <code>&lt;a:cubicBezTo&gt;</code> 曲线，逐根可改色</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-slide-01.png" alt="强度二·平涂赛璐璐插画：796色块与739透明线稿分层叠加" />
      <br /><sub><b>强度二 · 平涂赛璐璐插画（第 1 页）</b><br /><code>796</code> 块防漏白填色 + <code>739</code> 条透明描边，0 位图</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-slide-01.png" alt="强度三·复杂原画：透视、投影与185个PowerPoint原生线性渐变及10个径向光晕" />
      <br /><sub><b>强度三 · 透视/投影/渐变原画（第 1 页）</b><br /><code>185</code> 个原生 <code>&lt;a:gradFill&gt;</code> + <code>10</code> 个径向光晕，<code>14,360</code> 贝塞尔段</sub>
    </td>
  </tr>
  <tr>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-slide-02.png" alt="强度一第2页：暖色底板验证100%真透明零白色遮罩" />
      <br /><sub><b>真透明实证（第 2 页）</b><br />置于暖色底板上，零白色遮罩贴片</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-slide-03.png" alt="强度二第3页：赛璐璐色块层与透明线稿层分层拆解" />
      <br /><sub><b>赛璐璐分层拆解（第 3 页）</b><br />左：<code>796</code> 纯色块底涂 · 右：<code>739</code> 透明开放线稿</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-slide-03.png" alt="强度三第3页：由粗到细原生渐变金字塔分层拆解" />
      <br /><sub><b>原生渐变金字塔拆解（第 3 页）</b><br />左：<code>L01</code> 421 块渐变底涂 · 右：<code>+L02</code> 1,141 块中景光影</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看：PowerPoint 16.0 实机 <code>Ctrl+A</code> 全选截屏与纯程序化航天矢量原件（48 KB）</b></summary>

<table>
  <tr>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选强度一 1027 条开放曲线" />
      <br /><sub><b>强度一 · PowerPoint <code>Ctrl+A</code></b>：1,027 条开放曲线逐根点亮控制柄</sub>
    </td>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选强度二 1535 个赛璐璐矢量形状" />
      <br /><sub><b>强度二 · PowerPoint <code>Ctrl+A</code></b>：1,535 个色块与描边线直接铺上画布</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选强度三 2111 个原生渐变与光晕形状" />
      <br /><sub><b>强度三 · PowerPoint <code>Ctrl+A</code></b>：2,111 个原生渐变/曲线/光晕形状全部原生可改</sub>
    </td>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/aerospace-ppt-ui-selectall.png" alt="PowerPoint 16.0 实机全选 HTR-V1 118 个机械零件与旋转文本框" />
      <br /><sub><b>纯程序化航天矢量（48 KB）· PowerPoint <code>Ctrl+A</code></b>：118 个零件 + <code>Bahnschrift</code> 原生旋转文本框（<a href="examples/ppt-engine-native-vector/HTR_Procedural_Aerospace_Vector.pptx">下载 .pptx 原件</a>）</sub>
    </td>
  </tr>
</table>

</details>

> 更多原理与本地复现说明见 [`examples/ppt-engine-native-vector/README.md`](examples/ppt-engine-native-vector/README.md) 与 [`svg-asset-pipeline.md`](skills/how-to-report/references/svg-asset-pipeline.md)。

---

## 组件图谱（176 类注册视觉资产 + 82 枚语义图标）

以下图谱涵盖的积木、连线、数据图表与图标，导出 PowerPoint 后均原生可选、可改色改字：

<table>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/05-argument-diagram-blocks.png" alt="流程、时序、泳道与归因图谱" />
      <br /><sub><b>流程、时序、泳道、BPMN 网关与因果归因</b>（支持跨部门多轨与自动避障连线）</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/07-roadmap-value-blocks.png" alt="矩阵、对比、辩论与决策图谱" />
      <br /><sub><b>对比矩阵、RACI 分工、现状/目标对比与分级拍板卡</b></sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/08-ft-charts-compare-rank.png" alt="68 种量化图表图谱" />
      <br /><sub><b>全量 68 种 FT 量化图表</b>（含瀑布桥、马赛克、桑基流、PCHIP 分布与差异标注）</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/11-semantic-icons-gallery.png" alt="82 枚语义矢量图标图谱" />
      <br /><sub><b>82 枚原生矢量图标</b>（含 IT/云网络架构专用图标，支持中英文调用与自由换色）</sub>
    </td>
  </tr>
</table>

---

## 接入你的 AI 助手（快速上手）

### 第一步：克隆仓库并安装依赖

```bash
git clone https://github.com/River-Singer/How-to-Report.git
pip install -r How-to-Report/skills/how-to-report/runtime/ppt-engine/requirements.txt
```

### 第二步：把任务交给 Claude Code / Codex / Cursor / Antigravity

复制下面这段话发给支持本地文件的 AI 助手（替换方括号内容即可）：

```text
请先读取 [仓库路径]/skills/how-to-report/SKILL.md，再根据 [材料路径] 制作一份汇报 PPT：
- 汇报对象：[给谁看，例如：管理层 / 评审会 / 客户]
- 汇报目的：[希望对方看完做出什么决定或理解什么结论]
- 汇报语言：[中文 / 英文]
- 公司模板：[可选，本地公司 .pptx 母版路径]
- 输出目录：[仓库外的任意可写目录]

请先给出《汇报方案.md》和事实来源分级（L1–L4）确认逻辑与页数，再生成 100% 原生可编辑 PPTX，并调用 [仓库路径]/skills/report-audit/SKILL.md 完成干净上下文独立盲审。
```

> **提示**：你不需要记忆任何 CLI 命令。AI 读取 `SKILL.md` 后会自动完成思路梳理、图型选型、测字防溢出、原生 `.pptx` 编译与独立盲审验证。

<details>
<summary><b>展开查看：离线组件浏览器与进阶 CLI 命令（可选）</b></summary>

```bash
# 导出离线交互式组件浏览器（打开目录内 index.html 预览全部 92 积木与 68 图表）
python -B skills/how-to-report/scripts/report_engine.py storybook-export --output /abs/work/storybook

# 按汇报意图推荐最贴切的图型与皮肤
python -B skills/how-to-report/scripts/report_engine.py route --intent "对比三套方案的成本与风险并给拍板建议"

# 检索整页模板与视觉皮肤
python -B skills/how-to-report/scripts/report_engine.py discover --templates
python -B skills/how-to-report/scripts/report_engine.py discover --styles

# 抽取公司 PPTX 母版为可复用企业主题包
python -B skills/how-to-report/scripts/report_engine.py draft --extract-theme /abs/corp.pptx --output /abs/work/theme-pack

# 测字预检 → 编译原生 PPTX 与 PNG → 确定性体检
python -B skills/how-to-report/scripts/report_engine.py measure --input /abs/work/author.json
python -B skills/how-to-report/scripts/report_engine.py build --for-audience --geometry-policy computed \
  --input /abs/work/author.json --output /abs/work/built --pptx /abs/work/report.pptx --render-pngs
python -B skills/how-to-report/scripts/report_engine.py doctor --input /abs/work/author.json --pptx /abs/work/report.pptx

# 绑定本地 Excel (.xlsx) 或 CSV 一键刷新图表与事实数
python -B skills/how-to-report/scripts/report_engine.py refresh --input /abs/work/author.json --output /abs/work/author.refreshed.json

# 干净上下文独立审计门禁
python -B skills/report-audit/scripts/audit_checklist.py inspect-brief --build-dir /abs/work/built
python -B skills/report-audit/scripts/audit_checklist.py verify --checklist /abs/work/audit-checklist.json --results /abs/work/audit-results.json
```

</details>

---

## 包含的三个 Skill

仓库采用单一源码（`skill-src/`）构建为三个自包含 Skill 包，可单装也可联动（**强烈建议同时安装 `how-to-report` 与 `report-audit`**，以启用完整的干净上下文独立审计门禁；若仅单装 `how-to-report`，须在交付说明中标明未执行独立审计）：

| Skill 包 | 适用场景 | 入口 |
|---|---|---|
| **How-to-Report** | 从零散材料 → 《汇报方案.md》 → 100% 原生可编辑 PPTX 的完整闭环 | [skills/how-to-report/SKILL.md](skills/how-to-report/SKILL.md) |
| **Business Discovery** | 先厘清复杂业务问题、核对事实与决策分岔，暂不急于做 PPT | [business-discovery/SKILL.md](business-discovery/SKILL.md) |
| **Report Audit** | 对任意汇报稿或 PPTX 执行宏观/中观（视线推演）/微观三尺度独立盲审 | [skills/report-audit/SKILL.md](skills/report-audit/SKILL.md) |

核心架构文档：[架构基线](docs/architecture-baseline.md) · [组件库与 Storybook](skills/how-to-report/references/ppt-storybook.md) · [汇报材料通用规范](skills/how-to-report/references/report-standard.md) · [图示选型与主次焦点](skills/how-to-report/references/diagram-logic-and-focus.md)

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
