# 离散微分几何（DDG）特征对齐网格与原生 `<a:gradFill>` 切面指南

> 适用场景：① 复杂原画、插画、光影透视与精细人物表情的 **PowerPoint 纯原生矢量重建**；② 商务汇报封面、过渡页与皮肤的 **低面数几何（Low-Poly）原生渐变底图**。全程零位图贴图（无 `<a:blip>`），每个三角形切面在 PowerPoint 中均可通过 `Ctrl+A` 单独选中、改色与调节点。

## 为什么传统全局 K-means 贴片会丢失表情与细节？

全局色块聚类只看全图像素面积占比：人物瞳孔高光、睫毛与嘴角仅占全图不到 0.1%，极易被合并成一团暗斑；同时天花板、墙面等大面积渐变背景又被迫切成大量不自然的锯齿色带。

## 离散微分几何（DDG）+ 原生渐变切面管线

`scripts/presentation_ddg_mesh.py` 将图像视为嵌入五维时空-色彩流形 $M \subset \mathbb{R}^5$ 的二维曲面，用四步可组合算子逼近 PowerPoint DrawingML 性能上限：

1. **一/二阶基本形式特征场（`compute_differential_fields`）**：
   - 计算 RGB 梯度模长 $\|\nabla I\|$（捕获墨线、眼线、材质边界）与离散海森范数 $\|\nabla^2 I\|_F$（捕获高光、腮红、光晕曲率变化），支持对人物面部/核心关注区传入 `roi_boxes` 做定向密度加权。
2. **误差驱动自适应三角剖分 + 5D QEM 简化（`refine_mesh_greedy_error` + `simplify_mesh_qem`）**：
   - 采用 Garland–Heckbert 误差驱动贪心插点，将新顶点直接落到当前线性拟合误差最大的像素上（自动把高密度微切面灌注进眼睛、高光、发丝与褶皱）；必要时可用 5D 时空-色彩二次误差度量（QEM）边折叠在平坦区合并冗余切面，严格锁定欧拉示性数 $\chi = V - E + F = 1$（由 `verify_manifold_topology` 强校验）。
3. **数据相关对角翻转与切向平滑（`flip_edges_ddt` + `smooth_mesh_tangential`）**：
   - 按 Dyn–Levin–Rippa 准则翻转凸四边形内部对角线，让三角边严丝合缝贴合画作笔触与明暗交界线；再用各向异性切向拉普拉斯平滑优化锐角质量而不模糊轮廓。
4. **精确仿射 Gouraud `<a:gradFill>` 求解（`fit_facet_gradfill`）**：
   - 对每个三角形内部像素做加权最小二乘线性色彩平面拟合，通过 $2\times 2$ 雅可比主特征向量求出最优线性渐变方向角 $\theta$，并严格按 PowerPoint `<a:lin ang="..." scaled="0"/>` 的外接矩形投影区间定位色标（`pos` 落于三角形真实投影区间，避免外接框截断扭曲内部斜率）；辅以微细同色圆角描边消除 Direct2D 抗锯齿发丝缝。

## 推荐调用方式

- **高精度原画 / 人物精细重建（测试与展示）**：
  `python scripts/presentation_ddg_mesh.py build-art --input art.jpg --output-pptx out.pptx --facets 5500 --ddt-passes 2 --smooth-iters 2 --roi x0,y0,x1,y1,4.0`
- **商务封面 / 皮肤低面数几何渐变底图（能力反哺汇报模块）**：
  `python scripts/presentation_ddg_mesh.py build-backdrop --output-pptx backdrop.pptx --facets 120`
- **自定义脚本组合**：AI 可直接 `import presentation_ddg_mesh`，按汇报或视觉需求自由调节 `--facets`、区域权重、色板或接入 `export_mesh_to_svg` 嵌入 `canvas_svg`。
