# 局部 SVG 资产

本流程用于在一页里创作图标、示意图和插图。页面主张、需要独立更新的标签和数值各有可编辑对象。局部 SVG 在自己的 `viewBox` 内表达形状与关系，整页 layout 树决定它在成品中的位置与尺寸。

## 从页任务决定画什么、怎么画、画多大

**确定这幅图帮助读者看见什么。** 先沿用本页已经成立的主张和事实，写出一句可从图面回答的问题。读者要辨认哪些对象、沿哪条关系读、什么容易看反？在已有 `request.purpose`、`subject`、`must_communicate` 和 `must_not_imply` 里说清必要区别。只保留会改变答案的图形细节。原始数值留给可改数的图表，需要逐项查阅的字段和结论留在可编辑正文。

**选择局部构图，再用 AI 原生能力画。** 找一个读者能对照的参照物，确定哪些东西相同、哪处变化值得看。用位置表现空间，用相同尺度呈现比较，用包含关系表现层级；连接线的方向须有材料支持。先用单色轮廓让区别成立，再用填色、线重或前后遮挡引导视线。制作 AI 直接写局部 `.svg`，在自己的 `viewBox` 内按背景、主体、强调的次序安排对象。在 `request.composition` 记下实际采用的表达。需要分别移动、换行、改数据或供读者搜索的单位各自在布局树中占节点。作为一个整体缩放的插图可以有多个路径。

**从读者要辨认的细节反算所需空间。** 先给主图、并列小图或边注分配相应的容器，确定宽高比，再看最小有意义的开口、笔画或两条线路的间距。对于 `contain`，局部特征的输出尺寸等于设计尺寸乘以 `min(槽宽/viewBox宽, 槽高/viewBox高)`，槽宽和槽高取去掉内边距后的实际值。例图的路径线宽为 5 个图内单位，图宽为 440 个单位；若这次投影希望线宽至少约 3.5 px，净图宽需约 308 px，作者留出余量取 `min_width: 320`。这个取值随图的任务、字体、观看距离和画布改变。用叶节点的 `aspect_ratio` 和父布局约束表达尺寸，让引擎计算整页位置。

**在成页上验图。** 按正常 `build` 导出，读取 `layout/*.report.json` 的实际 frame，再看完整页面和最窄的预期用法。遮住图注还能否辨认要表达的差异？放回图注后标签是否各归其位？读者是否先看到本页主张？放小后辨不出的图，可去掉次要细节、调笔画和间隔或重分槽宽。用当前工程重建后再定稿。

[可直接构建的空间对照页](../assets/design-system/examples/spatial-comparison/author.json)把相同起点、还书台和隔断保持在同一尺度，只有通道开口与路线改变。两张图分别来自 AI 手画的[现状](../assets/design-system/examples/spatial-comparison/current.svg)和[提案](../assets/design-system/examples/spatial-comparison/proposed.svg)，标题与解读都是原生文本。在包外工作目录运行 `build --input <Skill>/assets/design-system/examples/spatial-comparison/author.json --geometry-policy computed --output built --pptx comparison.pptx`。其他页可用完全不同的图形与读序，沿用上述设计判断和尺寸核对方法。

## 作者声明

作者工程可选 `assets.visual`，版本 `0.1`。所有内部字段闭合，未知字段拒绝；不存在自报 `validation.status=passed` 的捷径。

```json
{
  "version": "0.1",
  "items": [{
    "id": "local-illustration",
    "version": 1,
    "type": "illustration",
    "path": "visuals/local-illustration.svg",
    "sha256": "完整原 SVG 文件的 64 位小写 SHA-256",
    "media_type": "image/svg+xml",
    "profile": "htr-svg-static-0.1 | htr-svg-illustration-0.2",
    "editability_target": "vector_picture",
    "alt_text": "图形的面向受众描述",
    "source": {"kind": "ai_generated", "ref": "本次手绘请求的记录位置或标识"},
    "request": {
      "purpose": "本图帮助理解的具体内容",
      "subject": "图中对象",
      "must_communicate": ["必须表达的区别"],
      "must_not_imply": ["不得暗示的业务关系"],
      "composition": "构图与留白意图",
      "background": "transparent",
      "aspect_ratio": 1.5,
      "palette": ["#0077C8", "#FFFFFF"],
      "style": "当前任务选择的图形风格说明"
    }
  }]
}
```

`type` 仅 icon / illustration。`profile` 支持 `htr-svg-static-0.1`（256 KiB / 512 元素 / 4,096 路径命令 / 1024px 预览）与 `htr-svg-illustration-0.2`（512 KiB / 1,500 元素 / 12,000 路径命令 / 2048px 预览，支持渐变与透明叠层）。版本为正整数；`source.kind` 为 supplied / ai_generated，ref 记录真实来源或创作请求身份，不把这项声明当授权或原创性的证明。必须表达/不得暗示可为空数组，不机械凑条数。palette 与 style 可省略；palette 若声明，使用实际六位颜色（`htr-svg-illustration-0.2` 允许局部 `url(#...)` 渐变引用）。它不是未经解析的 Token ID，不能把不存在的风格名称当已绑定资产。

asset_ref 使用稳定 ID，实际版本和 SHA 由该工程 item 确定，不能同时给 `path`。原图片 path 路径保留旧合同，不自动获得新 profile 的认证。资产可被多页使用；使用页和节点从实际渲染调用派生，不维护另一份 page_refs / claim_refs。没有前版历史，工具不能证明版本曾递增；修改记录沿原作者修订机制保留。

## 可编辑画布的原生连接

常规依赖关系优先用 [topology 计算布线](ppt-layout.md#计算拓扑与原生曲线)。局部概念图确实需要自画时，把下列 SVG 放进 `ui.custom_svg` 或 `canvas_svg` 的 `svg` 字段，交给父布局计算槽位。示例只演示节点和端口。实际听众稿沿[汇报材料通用规范](report-standard.md)核对图意、标签、`copy_budget` 和 `voice_flags`。

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 160">
  <line id="transfer" x1="130" y1="80" x2="300" y2="80" stroke="#0077C8" stroke-width="2"
        data-htr-connector="true" data-htr-require-snap="both"
        data-htr-start-node="left" data-htr-start-site="3"
        data-htr-end-node="right" data-htr-end-site="1"/>
  <rect x="10" y="50" width="120" height="60" data-htr-snap-node="left" fill="#333F48"/>
  <rect x="300" y="50" width="120" height="60" data-htr-snap-node="right" fill="#0077C8"/>
</svg>
```

- 用 `data-htr-snap-node` 登记画布内唯一的叶节点名。可先写线再写节点。普通 SVG `id`、`g` 组名和组吸附名不能代替目标。矩形和圆角矩形的上、左、下、右中点依次用 0、1、2、3，圆和椭圆用 0、2、4、6。
- 只有需要双端吸附才加 `data-htr-require-snap="both"`。试排检查两端的声明与接触，拒绝静默转为图片。`build --geometry-policy computed --for-audience` 发布前再核对原生连接器的目标、站点和实际接触。单端引线、装饰线可省略该要求。重名、站点越界和别名冲突应先修正。
- 源回执 `engine-receipt.json` 的 `pages[].objects[].canvas_svg.snap_diagnostics` 与最终检查的 `pages[].connections` 分开读取。`dynamic_snap_connectors` 沿用 `any_bound` 的口径，每条已绑定至少一端的线计一次。`single_bound`、`both_bound`、`both_contact` 分别计单端、双端和双端接触。只有给出明确要求才有 `matched`。缺少本版意图时为 `null`。先看 `issues` 和每条线的 `start/end`，区分缺引用、目标错误、站点错误和悬空。接触容差为 3 EMU。
- 独立检查原生文件时，可调用 `pptx_facts.inspect_pptx_facts(path, expected=...)`。外层键是实际幻灯片部件名，例 `"ppt/slides/slide1.xml"`，值是下列要求数组。连接器和目标分别按本页唯一名称或字符串 `native_id` 选择，重名可加 `parent` 指定直接父组名称。须从当前文件核对身份，端口要求取自原始意图，禁止由实物接线倒推。与当前绑定声明矛盾时先核对版本。

```json
[{"name":"gate--transfer-1","start":{"name":"left","site":3},"end":{"name":"right","site":1}}]
```

示例使用 `id="gate"` 的画布。组平移、缩放、翻转及受支持的叶节点直角旋转可换算到页坐标。组本身的站点、任意路径和未支持变换的接触为未知。另存后重新核对声明。静态接触无法证明线条全程避障、文字可见或手拖后仍然跟随，这些项目需分别验收。

## 可编辑分层插画与程序化曲线合成（原生 `<a:cubicBezTo>` + `<p:grpSp>` + 旋转文本框）

除手写轻量概念图与双流 `svgBlip` 原画外，遇到复杂技术剖面、高精度几何造型、手绘线稿或解析数学曲线时，**不要在文档里硬套固定曲线模板，也不要把低清位图暴力描摹成碎片，更不要手敲几百个折线坐标**。引擎已提供纯 Python 标准库几何基元，制作 AI 可按需临时编写简短 Python 脚本，将数学曲线、分层矢量与原生旋转文字直接编译为 PowerPoint 原生可编辑对象（0 张位图 `<p:pic>`）：

- **曲线合成与线稿基元**（`scripts/presentation_curve_fit.py` + `scripts/presentation_ui_styles.py`）：
  - **κ-Curves 局部最大曲率 $G^2$ 插值（稀疏关键点首选）**：`fit_kappa_curve_path(points, closed=...)` 与 `render_kappa_curve_svg(...)`（Yan et al., SIGGRAPH 2017 纯标准库实现）直接穿过每个稀疏锚点并自动把局部最大曲率落在锚点上、保持 $G^2$ 曲率连续，同时无损升阶为精确三次贝塞尔 `<a:cubicBezTo>`；专门弥补传统三次贝塞尔手调控制柄易塌陷/鼓包的短板，广泛服务于业务图示（如 `milestone_wave` `curve_mode="kappa"`）、视线引导弧、有机区域分隔与定制皮肤装饰线；
  - **纯程序化/参数化构造（密集解析轮廓首选）**：`fit_parametric_curve(fn, t0, t1)` 与 `build_tapered_ribbon_path(...)` 结合解析直线/三次贝塞尔曲线、正多边形与数学圆弧，逐部件构建无锯齿、零压缩伪影的机械/技术/示意图；
  - **手绘/插画线稿亚像素矢量化（直接 CLI 一键调用，忠实保留复笔风格不强行“调优”归并）**：`report_engine.py trace-lineart --input <sketch.jpg> --output <sketch.svg> [--pptx <sketch.pptx>]`：
    - 默认 `--mode layered_ink`（**高还原三色阶线稿首选**）：底层运行 `trace_lineart_multitone_grid`（温和保边降噪 + 三层连续亚像素 Marching Squares：`L01_soft_graphite_lines` 浅铅发梢/轻排线 → `L02_primary_ink_strokes` 主墨线 + 孔洞内部亮度采样保排线 → `L03_deep_ink_accents` 深墨瞳孔/睫毛/折痕），导出 3 个命名 PowerPoint 选择窗格图层组与 0 贴图 `<a:cubicBezTo>` 矢量形状；**严禁合并/抹平复笔，同一轮廓两根线视为笔触与绘画风格如实保留**；
    - 可选 `--mode open_curves`（**100% 透明开放曲线集、零白色遮罩、彩色底板可用**）：底层运行 `trace_lineart_open_curves_grid`（先 2× 双三次放大保双线分离不粘连 → 精确欧氏距离变换还原每笔真实粗细 → 4 级浓淡墨色 + 独立实心深墨重音点），平铺 `ungroup_root=True` 直接在 PPT 中逐笔选改；
    - 可选 `--mode contour`（单层轻量轮廓）与 `--mode centerline`（仅限等宽工程/CAD 简图）；
    - **能力边界**：均属于几何矢量化（忠实还原原画笔触），若需全新构图或跨风格重绘须先经生图模型产出原图再矢量化；
  - **亚像素标量场轮廓与孔洞树**：`extract_subpixel_isocontours(grid, level)` + `build_contour_nesting_tree(loops)` + `taubin_smooth(...)` + `detect_corners_multiscale(...)` + `fit_cubic_bezier_path(...)`，自动分离外轮廓与内孔洞并消除二值阶梯。
- **分层堆叠、混合文本框与画布分组模式**（`scripts/presentation_layered_polygons.py` + `canvas_svg`）：
  - 将对象拆为从底到顶的语义图层 `layers[]`（底层完整部件托底、独立小部件分体建模，孔洞转为上层正多边形覆盖以避开 PowerPoint 忽略 `fill-rule="evenodd"` 的缺陷），经 `solve_z_order_dag()` 解出无环画家序并按需 `apply_seam_bleed()` 防接缝漏白；
  - **字母数字与标号优先用原生旋转文本框**：`layers[].shapes[]` 原生支持 `kind="text"`（含 `rotate_deg`、`letter_spacing`、`text_anchor` 与 `data-pptx-shape-name`），编译为 PowerPoint 原生 `<p:sp><p:txBody>` 可直接改字；仅透视变形徽章或定制字形采用纯数学矢量几何，切勿把平视字母/数字描成杂乱多边形；
  - `compile_layered_svg(scene, mode="composite" | "progressive" | "wireframe" | "exploded")` 生成带 `<g data-htr-layer="...">` 的分层 SVG；
  - 放入 `canvas_svg` 并显式声明 `role="illustration"`、`render_mode="native"` 即解锁原生高密度插画档位（`2 MiB / 3,500 元素 / 60,000 路径命令`，普通业务页 `diagram` 继续锁死既有严格预算）。分组模式二选一：
    - `preserve_layer_groups=True, ungroup_root=False`：在 PowerPoint 中保留嵌套命名图层组 `<p:grpSp>` 与可读选择窗格名称；
    - `preserve_layer_groups=False, ungroup_root=True`：拆掉外层大组框，把所有独立路径与曲线直接铺到幻灯片 `<p:spTree>` 画布（`Ctrl+A` 即全选散落对象，适合开放曲线集与 `DISSASSEMBLED` 视图）。

## 已支持的静态与高阶插画 profile

除下述严格静态图标/图形档 `htr-svg-static-0.1` 外，v0.37.3 新增面向 AI 手画原画与编辑插画的 **`htr-svg-illustration-0.2`** 档（512 KiB、1,500 元素、24 层、12,000 路径命令、`2048px` 高分透明 PNG 回退），允许 `<linearGradient>` / `<radialGradient>`、`<clipPath>`、`<mask>`、`<pattern>`、`<filter>`、圆弧 `A/a` 与透明叠层，仍严格拒绝脚本、事件句柄、`foreignObject`、动画与外链，并经 OOXML 双流 `<asvg:svgBlip>` 无损嵌入 PowerPoint。四类原画编排积木（`ui.editorial_split` / `ui.annotated_illustration` / `ui.hero_backdrop` / `ui.spot_card_grid`）及克制红线见 [AI 手画 SVG 原画与插图使用与排版规范](ppt-handoff.md#ai-手画-svg-原画与插图使用与排版规范)。

`htr-svg-static-0.1` 只接收 UTF-8、SVG namespace、有效正尺寸 viewBox。支持 g、defs、title/desc、基础几何、无圆弧命令的 path，以及经过既有展开器处理的同文档 use/symbol。根 svg 的 transform 明确拒绝（可改用子 g 的 transform）；形状/use 下不能嵌套图形子节点，避免渲染器忽略它们却被记成已显示。文本标签应由原生 text leaf 绘制。路径/点列/transform 使用既有完整语法解析，不容忍未消费后缀。

画笔只接受 `#RRGGBB` 或 `none`。支持 fill-rule、有限描边、线帽和连接；背景透明，不删除合法白色。首版不支持非 1 的整体 opacity、部分透明的 fill/stroke：本机 svglib 不能保证其语义，明确拒绝。fill-opacity / stroke-opacity 的 0 或 1 可用；实际全部透明会在预览阶段拒绝。

脚本、事件、链接、外部 href、图片、CSS/style/class、font、动画、foreignObject、渐变、filter、mask、clipPath、marker、任意 data-pptx 属性均拒绝。圆弧 A/a 也明确拒绝；circle / ellipse 可表达圆形。源文件不被自动修改，不静默栅格化、删元素或裁掉超界内容。

固定资源预算为 262,144 字节、512 元素、20 层、每元素 24 属性、4,096 路径命令、数值绝对值不超过 1,000,000，PNG 最长边 1,024。它们是本地产品预算，非 SVG 标准或通用插图容量。use 展开前、后均检查，拒绝循环和复制膨胀；用户不能通过自报 profile 参数提高上限。

几何界使用曲线控制点凸包和保守描边/miter 外扩，再应用 affine 变换。不能证明落在 viewBox 内会报告 `boundary_unproven`；这不等于精确可见范围。实际 PNG 的 alpha 非空、尺寸、模式和 bbox 另行记录，不能从 bbox 非空推断主体完整或审美合格。

## 实际预览与图片资源

同一运行时 profile 实现由 HTR 与内部图片转换器调用。规范化不依赖进程中的 XML namespace 注册；原件、规范 SVG 和 PNG 分别保留完整 hash。新预览是精确目标尺寸、straight-alpha RGBA；svglib 路径显式使用 rlPyCairo，将其实际预乘缓冲转成 PNG 的直通 alpha，保留白色实体与透明边缘。渲染器、库版本、尺寸和实际像素证据随收据记录；不缓存未验证产物。

该可选路径还需可用的 SVG 渲染器：在基础依赖外安装 [requirements-svg-assets.txt](../runtime/ppt-engine/requirements-svg-assets.txt) 可获得已测的 svglib/ReportLab/rlPyCairo 组合；Pycairo 须在本机可用。既有选择器仍优先选择可用 CairoSVG，收据记录实际后端；缺失或失败以明确预览诊断拒绝，不冒称完成。此额外依赖不进入独立 BD。

页面内部 SVG 图片以一个 `p:pic` 保存，普通 blip 引用 PNG，SVG 扩展引用矢量源，两资源共用 frame/crop。`data-pptx-svg-profile` 只是要求转换器重新核验实际字节的格式请求，不代表已通过；未知 profile 拒绝。预览与最终 fallback 调用同一规范化/渲染入口，最终 ZIP 必须核实际媒体 hash，而非只检查字段存在。

vector_picture 表示单个矢量图片，不承诺内部 Path 可分别修改。文件实际打开、成图、保存重开，以及图片移动/缩放/裁剪各需对应目标宿主证据；不能用原生文字编辑或 XML 结构通过代替。底层修复弹窗未观察时仍为 unknown。内容质量、视觉质量、Controller 接纳均不因资产校验自动升级。

## 实际制作入口

```text
python <Skill>/scripts/report_engine.py visual-validate --input AUTHOR.json --output NEW_PREVIEW --assets ASSET_ROOT
python <Skill>/scripts/report_engine.py build --input AUTHOR.json --output NEW_PROJECT --assets ASSET_ROOT --geometry-policy computed --pptx NEW.pptx
```

预览默认校验全部声明，也可重复`--asset ID`明确选择。输出目录必须不存在；失败不发布新目录或改源文件。预览有实际SVG/PNG、版本与hash，但`bound_to_pages=false`，不冒称资产已经进入正文。

下例把 `viewBox="0 0 180 120"` 的局部插图放入纵向 `column` 容器，随父槽宽度缩放。

```json
{
  "id": "illustration-node",
  "type": "leaf",
  "aspect_ratio": 1.5,
  "element": {"type": "image", "asset_ref": "local-illustration", "fit": "contain"}
}
```

资产的 `request.aspect_ratio` 用于核对 SVG 的 `viewBox`。图片叶上的 `aspect_ratio` 用于计算自然高度。父容器横向拉伸、纵向留足空间时，分给叶的净宽从 282 px 调到 564 px，引擎将这张插图从 282×188 排到 564×376。在已有定宽定高的槽内，`fit: "contain"` 让完整图形等比放入，空余部分留白。

`asset_ref` 用于实际 layout image leaf（含支持的 layout interior）；scene/template/recipe 内部引用尚不支持。声明未被实际使用时，build 不读取其文件；未知 ref、同时给 path 和 asset_ref 均拒绝。

`visual_items`校验声明，`VisualAssetSnapshot.image`在同次构建读取并验证实际采用的源字节；renderer直接物化其规范SVG、PNG和保留原件，不再读path。正常build收据的visual_assets记录每项实际page/node uses、source/request/规范SVG/PNG身份、未使用声明和not_assessed质量。对象映射记录visual_asset_ref，内容诊断给出本页实际使用投影。声明修订的affected_pages按真实使用页提示；正常build仍全稿重算，不冒称局部编译。

compiler实际身份纳入资产helper与profile桥接器，运行时身份覆盖共享profile/转换器；palette/schema沿现有data_dependencies。发布rename前重读已使用源、声明和编译依赖，不信任自报passed。plain path沿原兼容路径；未opt-in的旧assets元数据保持原合同。该入口不运行模型、不建立第二资产库，也不提高来源、视觉或业务质量的审阅状态。
