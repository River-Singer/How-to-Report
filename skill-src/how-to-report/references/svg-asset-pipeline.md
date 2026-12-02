# 局部 SVG 资产

本合同管理单独的 icon / illustration。页面正文、真实数据图表和可审计的流程、关系仍由对应内容与引擎能力承担；局部 SVG 不承载整页制作，不用它规避计算布局。SVG 的 viewBox 是资产自身坐标；页面位置和尺寸由持久 layout 树求解。

先说明这项图形要帮助听众理解什么、不得暗示什么，再制作项目内 SVG。图形可以省略，不为装饰强加图片。查验实际 PNG 预览，按需要修订原件；通过结构与像素检查仍须判断语义、风格、透明区及主体是否完整。预览不是 Office 验收。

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
    "profile": "htr-svg-static-0.1",
    "editability_target": "vector_picture",
    "alt_text": "图形的面向受众描述",
    "source": {"kind": "supplied", "ref": "本地提供者或来源说明"},
    "request": {
      "purpose": "本图帮助理解的具体内容",
      "subject": "图中对象",
      "must_communicate": ["必须表达的区别"],
      "must_not_imply": ["不得暗示的业务关系"],
      "composition": "构图与留白意图",
      "background": "transparent",
      "aspect_ratio": 1,
      "palette": ["#0077C8", "#FFFFFF"],
      "style": "当前任务选择的图形风格说明"
    }
  }]
}
```

`type` 仅 icon / illustration。版本为正整数；`source.kind` 为 supplied / ai_generated，ref 记录真实来源或创作请求身份，不把这项声明当授权或原创性的证明。必须表达/不得暗示可为空数组，不机械凑条数。palette 与 style 可省略；palette 若声明，使用实际六位颜色，含继承及默认填色都须一致。它不是未经解析的 Token ID，不能把不存在的风格名称当已绑定资产。

asset_ref 使用稳定 ID，实际版本和 SHA 由该工程 item 确定，不能同时给 `path`。原图片 path 路径保留旧合同，不自动获得新 profile 的认证。资产可被多页使用；使用页和节点从实际渲染调用派生，不维护另一份 page_refs / claim_refs。没有前版历史，工具不能证明版本曾递增；修改记录沿原作者修订机制保留。

## 已支持的静态 profile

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

作者layout的图片叶示例：`{"id":"illustration-node","type":"leaf","width":240,"height":240,"element":{"type":"image","asset_ref":"overview-icon","fit":"contain"}}`。width/height是容器约束，最终frame由solver计算。asset_ref仅用于实际layout image leaf（含支持的layout interior）；scene/template/recipe内部引用尚不支持。声明未被实际使用时，build不读取其文件；未知ref、同时给path和asset_ref均拒绝。

`visual_items`校验声明，`VisualAssetSnapshot.image`在同次构建读取并验证实际采用的源字节；renderer直接物化其规范SVG、PNG和保留原件，不再读path。正常build收据的visual_assets记录每项实际page/node uses、source/request/规范SVG/PNG身份、未使用声明和not_assessed质量。对象映射记录visual_asset_ref，内容诊断给出本页实际使用投影。声明修订的affected_pages按真实使用页提示；正常build仍全稿重算，不冒称局部编译。

compiler实际身份纳入资产helper与profile桥接器，运行时身份覆盖共享profile/转换器；palette/schema沿现有data_dependencies。发布rename前重读已使用源、声明和编译依赖，不信任自报passed。plain path沿原兼容路径；未opt-in的旧assets元数据保持原合同。该入口不运行模型、不建立第二资产库，也不提高来源、视觉或业务质量的审阅状态。
