# 企业与场景专属模板库（Enterprise & Scenario Template Library）

本目录用于存放**特定企业 / 特定汇报场景**的 PPT 母版主题包（Theme Pack），实现“即插即用、源码与私密资产严格隔离”。

- **公开仓库保持空目录**：本仓库 Git 仅跟踪本说明文件；所有具体企业的 `.pptx` 母版、Logo 与主题包目录均由 `.gitignore` 屏蔽，严禁提交到公开 Git。
- **即插即用目录结构**：每个已安装的企业模板独占一个子目录 `assets/enterprise-templates/<template-id>/`：

```text
assets/enterprise-templates/
  README.md
  <enterprise-slug>/
    theme-pack.json        # 含 id、label、aliases（中英文别名）、scenarios、theme_slots、fonts、role_backgrounds、chrome
    assets/
      bg-cover.*           # 封面母版底图（支持全出血背景图与半透明底纹自动白底合成）
      bg-content.*         # 正文母版底纹（浅色底纹保留，自动避让 Logo 与保密栏）
      bg-closing.*         # 封底母版底图
      logo*.png            # 封面 / 正文 / 封底各角色品牌 Logo
```

## 使用方式

1. **提取企业 3 页母版（封面 / 正文 / 封底）为标准 Theme Pack**：

```text
python -B "<HTR>/scripts/report_engine.py" theme-extract \
  --pptx "<企业母版.pptx>" \
  --output "<输出目录>/<template-id>" \
  --id "<template-id>" \
  --label "<企业标准 16:9 模板>" \
  --aliases "<企业中文名>,<英文简称>" \
  --scenarios "通用汇报,管理层审议,项目评审"
```

2. **将提取出的 `<template-id>/` 放入本目录后即可免路径按别名调用**：
   - 查询已安装模板：`python -B "<HTR>/scripts/report_engine.py" templates`
   - 按自然语言别名检索：`python -B "<HTR>/scripts/report_engine.py" templates --query "<企业中文名或简称>"`
   - 在 `storyline.json` 或 `author.json` 中直接声明 `"theme_pack": "<企业中文名或 template-id>"`，引擎自动套用封面/正文/封底母版、品牌色阶、字体、各角色 Logo、保密级别底栏、安全页边距与页眉右避让区，同时坚守正文 14pt、标注 ≥9pt 与黑灰白结构主色底线。
