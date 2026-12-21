# `ppt-engine` 原生矢量绘图能力实证（0 位图 · 纯 DrawingML 曲线与旋转文本框）

本目录收录两套 **100% 原创、无第三方版权争议** 的 PowerPoint 原生矢量实证 `.pptx`、完整复现脚本与 Microsoft PowerPoint 16.0 实机截图，用于直观检验 `ppt-engine` 的两条原生绘画路线：

1. **纯程序化参数几何 + 原生旋转文本框**：[`HTR_Procedural_Aerospace_Vector.pptx`](HTR_Procedural_Aerospace_Vector.pptx)
   - 复现脚本：[`build_procedural_aerospace.py`](build_procedural_aerospace.py)（纯 Python 数学公式 + `presentation_layered_polygons.py`，零位图、零外部素材）；
   - 包含 **9 个语义图层组**（`L00` 大气斜带 → `L01` 尾焰马赫环 → `L02` 5 支独立抛物面钟形喷管 → `L03` 连续三次贝塞尔箭体与整流罩 → `L04` 碳纤维级间段与焊缝 → `L05` 4 条折叠着陆腿 + 2 片钛合金格栅舵 → `L06` RCS 姿态推力器与天线 → `L07` 数学轨道徽章 → `L08` 原生旋转文本框）；
   - `HTR-V1`、`STAGE-1`、`ORBITAL` 均为 **PowerPoint 原生旋转文本框**（`<p:sp><p:txBody>`，含精确倾角 `rot` 与字距 `spc`，可直接双击改字）；
   - 第 1 页为命名 `<p:grpSp>` 分层成品；第 2 页采用 `ungroup_root=True` 直接铺在画布 `<p:spTree>`（PowerPoint 中按 `Ctrl+A` 即可全选全部独立零件与文本框）；第 3 页为 8 层分体爆炸装配图。

2. **原创钢笔线稿 → 100% 透明开放三次贝塞尔曲线集**：[`HTR_Original_Ink_Open_Curves.pptx`](HTR_Original_Ink_Open_Curves.pptx)
   - 复现脚本：[`build_ink_open_curves.py`](build_ink_open_curves.py)（调用 `presentation_curve_fit.py` 骨架分解 + 交叉口顺向续接 + Philip Schneider 最小二乘三次贝塞尔拟合）；
   - 摒弃“实心黑块 + 白色遮罩贴片”伪透明做法，输出 **100% 透明 `<a:noFill/>` 开放 `<a:cubicBezTo>` 曲线集**（圆端帽 `stroke-linecap="round"`，保留真实笔锋粗细变化）；
   - 第 1 页采用 `ungroup_root=True` 将数百条透明曲线直接铺上幻灯片画布（无外层大组框，按 `Ctrl+A` 每根曲线独立高亮、单点拖动与改色）；第 2 页放在暖色宣纸底板（`#F5EFE4`）验证零白色遮罩；第 3 页按主体语义分色（丹顶鹤头颈 / 羽翼身姿 / 松枝松针 / 祥云）。

## 本地复现命令

```bash
# 在仓库根目录（project/）下执行：
python -B -X utf8 examples/ppt-engine-native-vector/build_procedural_aerospace.py
```

所有导出文件均经本机 **Microsoft PowerPoint 16.0** 实机打开导出 `1920×1080` PNG，并通过另存重开（SaveCopyAs Roundtrip）检验逐像素误差 **`MAE = 0.00000`、`Max Diff = 0`**，且全部幻灯片 `<p:pic> == 0`。
