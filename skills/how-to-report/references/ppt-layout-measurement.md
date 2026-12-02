# 布局与图层计算器

在真实作者工程试排、解释溢出原因、核对文字和复杂图层时使用。输入仍是普通作者 JSON；AI填写内容、关系、容器及约束，不需要另写 Python 或手工给 frame。

## 正常调用

从安装目录运行下列命令，输出路径换成工作工程中的新路径。输入可先直接采用包内合成样例：

```powershell
python scripts/report_engine.py measure-layout --input assets/design-system/examples/layout-measurement.json --report D:/work/measurement.json
python scripts/report_engine.py build --input assets/design-system/examples/layout-measurement.json --output D:/work/measured-project --pptx D:/work/measured.pptx --geometry-policy computed
```

`--page ID`可重复以选择页面；`--profile ID`、`--tokens PATH`二选一，和作者声明的profile一致；`--assets DIR`指定相对图片资源的根目录。正常默认是`computed`；历史scene重放须显式`--geometry-policy legacy-replay`。不覆盖已有报告，不在Skill安装包内写工作产物。输入无效或页面溢出返回失败与具体诊断；不生成部分成功作者或声称已经出PPT。

计算器复用`layout-preflight`：同一次事实解析、主题加载、layout求解、组件展开、SVG输出与文字fit校验。成功SVG只增加一次观察，不运行第二套排版器。报告保存输入和tokens摘要、页ID、真实阶段耗时；总耗时包含子阶段，不能再次相加。耗时不含解释器启动与报告文件发布。

## 流式宽高和外距

单位为SVG px，`1 px = 0.75 pt`。`margin`是非负标量或`[left,top,right,bottom]`。叶或容器的`width/height`指内容框，外框额外包含margin。相邻margin相加、不折叠；根margin在画布内部预留。padding在内容框内缩进；gap只分隔兄弟项。正文行距、段落间距由文字tokens控制，不能混用容器gap代替。

- row：宽度为子项外框宽度之和＋gap×(n−1)＋左右padding；高度为最大子项外框高度＋上下padding。
- column：宽度为最大子项外框宽度＋左右padding；高度为子项外框高度之和＋gap×(n−1)＋上下padding。
- grid：先求固定/auto/fr轨道与span，再按真实列宽测量，逐行取最大高度。跨列宽度含其内部column_gap，不把跨列子项重复累计。
- margin参与basis、grow/shrink、min/max与跨列外框分配；surface仍只画内容框，连接器保留用户节点ID。

独立算例：两个100×80、150×40矩形，各margin4，容器padding12、gap8，行向占用298×112，列向占用182×168。此算例说明容量，不是推荐幻灯片的业务布局。

边界：不支持负margin、margin折叠、absolute定位。直接`uniform_components`或`columns.auto_fit="content"`子项暂不允许margin；用父padding/gap或显式轨道。overlay 中每个子项的 margin 计入自己的外框。共享区域在两个轴上分别取最大外框尺寸，加上父 padding。节点报告保留 child_order 与实际 paint_order；SVG 层序逐对象见 layers.atoms。

`measurement.flow.nodes`逐项保存`frame`内容框、`outer_frame`外框、margin、有效padding、实测文本行数、组件内在尺寸、grid_cell及来源路径。`required/available/slack`说明当前求解分配下的流式占用；grow/justify可能使用剩余空间，所以它不是全局最小内容宽高。`minimum_accepted_height`是当前求解器的下限，不能直接宣称最少页数。模板/旧recipe没有持久flow树时，流式所需宽高为null并解释原因；仍测量实际绘图层。

## 文字：测量与限制

正常构建继续使用共享DrawingML字宽表和cluster fallback，按实际字体、字重、可用宽度、insets、行距与段距计算换行、baseline和可见包络。报告读取渲染器已经生成的行，保留runs；富文本用当行最大字号形成保守竖向包络，不能只看父字号。原始SVG首行直接放在text节点时也计入。

若本机有可用`uharfbuzz/fontTools`和可解析字体，报告额外观察真实字体的glyph advances、kerning差、ink bounds、字体文件SHA与face index。只解析TTC face0，并核对其实际家族/字重；无法精确匹配、缺字或italic/oblique时标unavailable，不冒充替代字体。glyph记录最多512条，实际数量和截断标记另存。

该可选观察**不参与当前布局**，不能说是PowerPoint逐像素字形测量。不保证目标软件字体fallback、段落BiDi、hinting、光栅像素或复杂文字效果。布局成功后仍需目标PowerPoint成图；发现输出与SVG行距不一致，应修导出链路，不能随意增大框或缩小字号掩盖。

## 图层、面积与遮挡

`measurement.layers.atoms`按实际SVG绘制顺序保存对象。背景/母版画布不计入内容面积。不同量不可混称：

| 报告字段 | 含义 |
|---|---|
| `exact_opaque_rectangle_union_px2` | 轴对齐、非圆角、纯色不透明矩形填充的精确并集；重叠只算一次 |
| `estimated_envelope_union_px2` | 已取得的包络并集，文字含安全余量；不是实际着墨面积 |
| `all_drawn_area_px2` | 只有所有覆盖均可核算才给总值；存在未知曲线/文字/图片等时为null |
| `visible_area_bounds_px2` | 可证明的可见面积上下界；未知后来图层保留不确定性 |
| `text_occlusion` | 全包络被已知不透明矩形覆盖、可能部分遮挡、无后续包络重叠、或未知 |

两个100×100矩形错位50：面积之和20,000，精确并集15,000。调换前后顺序并集不变，哪个对象被遮挡会改变。完整包络覆盖可确认文字被遮住；部分包络交集仅是候选，不能断言具体字像素消失。没有遮挡也不代表排版美观。

路径、圆角、旋转填充、透明混合、笔画/端帽/箭头、图片alpha、裁切和效果等没有认证的像素覆盖；曲线路径近似bounds和笔画可能超出包络，所以后续这些图层会保留可见性未知。圆/椭圆可给独立解析面积，任意多形状组合的精确并集仍未实现。不得把未知当0，也不能仅靠大装饰形状的填充面积宣称信息密度充足。

相交候选用x轴扫描线与y范围排除，密集极端情况仍可能平方增长；比较预算100,000，超预算保留`truncated=true`及未知可见性，不把未检查对象当安全。详细交叠记录最多1,000条，计数另存。语义上的故意覆盖与意外遮挡需要实际审阅。

## 与优化和审计衔接

先用`grid-compose`或普通layout表达真实页面任务，再`measure-layout`查尺寸、行数、外距、耗时和遮挡。若多页同叙事区可合并，使用`paginate`的显式分组与边界；若比较样式候选，使用`layout-quality`检查同内容/同字阶及可测量目标。计算器本身不改变正文、删数据、缩字、强行填满画布或给审美分数。

审核把几何通过、目标软件成图、内容完整/叙事、审美判断分别记录。缺字、未测图层或缺少PowerPoint检查不能转换成通过。
