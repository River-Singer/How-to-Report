# `ppt-engine` 原生矢量绘图能力实证（0 位图 · 纯 DrawingML 曲线 / 原生渐变 / 旋转文本框）

本目录收录两类 PowerPoint 纯原生矢量实证 `.pptx`、完整复现脚本与 Microsoft PowerPoint 16.0 实机截图，用于直观检验 `ppt-engine` 从**二次元三档梯度压测**到**纯数学程序化参数几何**的完整能力边界：

## 1. 红魔姐妹三档递进强度压测（东方 Project 同人二次创作，仅作非商业技术验证）

通用编译脚本：[`build_scarlet_3tier.py`](build_scarlet_3tier.py)（基于 `presentation_curve_fit.py`、`presentation_layered_polygons.py` 与 `canvas_svg` 原生 `<a:gradFill>` 提升管线，可对任意用户输入的线稿 / 平涂插画 / 复杂原画复现）。

1. **强度一 · 纯线稿 → 100% 透明开放三次贝塞尔曲线集**：[`Scarlet_Sisters_01_LineArt_OpenCurves.pptx`](Scarlet_Sisters_01_LineArt_OpenCurves.pptx)
   - `289 KB` · 3 页 · `1,027` 条 `<a:noFill/>` 开放曲线 + `4` 处深墨实心点缀 · `1,579` 条 `<a:cubicBezTo>` · `<p:pic> == 0`；
   - 第 1 页 `ungroup_root=True` 直接铺上画布（单根可选、可改色）；第 2 页暖色底板实证零白色遮罩；第 3 页按角色与羽翼部件分色。
2. **强度二 · 平涂赛璐璐插画（纯色填充、无透视/渐变）**：[`Scarlet_Sisters_02_FlatCel_Vector.pptx`](Scarlet_Sisters_02_FlatCel_Vector.pptx)
   - `815 KB` · 3 页 · `796` 块接缝外扩实色填色 + `739` 条透明开放描边线稿（共 `1,535` 原生对象）· `5,952` 条 `<a:cubicBezTo>` · `<p:pic> == 0` · 与参考图 `PSNR = 18.97 dB`；
   - 使用 `RETR_TREE` 偶数深度前景岛屿提取与接缝微外扩（`apply_seam_bleed`），还原赛璐璐动画「底层纯色块 + 顶层透明描边线稿」工业分层结构；第 2 页 `ungroup_root=True` 全选直接编辑；第 3 页为色块层与线稿层并排拆解。
3. **强度三 · 复杂光影原画（复杂配色、透视、投影、渐变）**：[`Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx`](Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx)
   - `1.98 MB` · 3 页 · `2,111` 原生形状 · **`185` 个最小二乘 SVD 拟合的 PowerPoint 原生线性渐变（`<a:gradFill><a:lin/>`）** + **`10` 个 64% 提前归零羽化的原生径向光晕（`<a:gradFill><a:path path="circle"/>`）** + `320` 条细轮廓强调线 · `14,360` 条 `<a:cubicBezTo>` · `<p:pic> == 0` · 与参考图 `PSNR = 20.30 dB`（`MAE = 13.35`）；
   - 采用**残差驱动由粗到细三层矢量绘画金字塔**：`L01`（K=18 全覆盖渐变底涂）→ `L02`（K=48 残差增益排序中景明暗）→ `L03`（非模糊高对比微细节）→ `L04`（零硬边径向光晕）→ `L05`（细轮廓强调）；
   - **真实工程边界说明**：在单页 ~2,100 形状 OOXML 预算下，宏观建筑透视、棋盘格地板反光、血月光晕与神枪火焰高度还原；但广角人物中仅占约 `8 px` 的眼部虹膜微结构与连续半透明体积雾会呈现厚涂矢量海报感，若需特写级人脸精修建议叠加局部高精矢量层。

## 2. 纯程序化参数几何 + 原生旋转文本框（48 KB · 零位图描摹）

- **原生 PPTX 原件**：[`HTR_Procedural_Aerospace_Vector.pptx`](HTR_Procedural_Aerospace_Vector.pptx)（`48 KB` · 3 页 · 9 语义图层 · `118` 原生对象 · 含 3 个原生旋转文本框 · `<p:pic> == 0`）
- **零依赖复现脚本**：[`build_procedural_aerospace.py`](build_procedural_aerospace.py)（纯 Python 数学公式 + `presentation_layered_polygons.py`，零位图、零外部素材）；
- `HTR-V1`、`STAGE-1`、`ORBITAL` 均为 **PowerPoint 原生旋转文本框**（`<p:sp><p:txBody>`，含精确倾角 `rot` 与字距 `spc`，可直接双击改字）；第 3 页为 8 层分体爆炸装配图。

## 本地复现命令

```bash
# 在仓库根目录（project/）下复现纯程序化航天矢量样例：
python -B -X utf8 examples/ppt-engine-native-vector/build_procedural_aerospace.py

# 使用你自己的三档参考图复现红魔姐妹同类三档矢量压测：
python -B -X utf8 examples/ppt-engine-native-vector/build_scarlet_3tier.py \
  --tier1-ref /abs/lineart.png --tier2-ref /abs/flat_cel.png --tier3-ref /abs/key_visual.png \
  --out-dir /abs/out --work-dir /abs/work
```

所有导出文件均经本机 **Microsoft PowerPoint 16.0** 实机打开导出 `1920×1080` PNG，并通过另存重开（SaveCopyAs Roundtrip）检验逐像素误差 **`MAE = 0.00000`、`Max Diff = 0`**，且全部幻灯片 `<p:pic> == 0`。
