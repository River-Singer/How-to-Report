# 随包原生页档案

`catalog.json` 使用既有 native catalog 协议。当前只发布用户指定的 `native:business-blue:p0250:page`：原商务蓝源文件第 250 页“年度工作计划”，以及该页的 38 个原生对象索引。单页包只有该页和 17 个必要 OPC 部件，保留原页码、对象绑定、主题、文字、字体和样式；其余源页未分发。`provenance.json` 记录原源文件、原索引、原压缩包和派生单页包的 SHA-256 身份。预览复制自已有源页成图；打包操作本身没有重新运行 PowerPoint。

安装目录搬移后仍可直接查询和实例化，无需工作区或外部 catalog：

默认目录只展示完整页；38个子对象沿已有 `visible_default=false` 保留供层级追溯和显式查看。子对象预览是源页对应区域，可能含邻近或遮叠内容，不是独立摘取后的成图。

```text
python <Skill>/scripts/report_engine.py catalog native:business-blue:p0250:page
python <Skill>/scripts/report_engine.py catalog-build --request <request.json> --pptx <new.pptx>
```

```json
{"asset_ids":["native:business-blue:p0250:page"]}
```

这是原生源结构保留，不是日期或任务数量变化后的语义自动排版。`automatic_reflow=false`；`texts` 仅支持查询结果中的真实 text slot、单个文本 run、长度不超过源字符数的替换。字符数约束不保证新字形适配，替换后的实际 Office 显示仍需检查。整页不能混入多原生对象的网格组合，也没有获得 computed 新稿的注册资格。源蓝配色只属于此档案，不替换全局 Classic tokens。

显式 `--catalog` 补充安装包目录。相同 ID 的原源与完整资产身份一致时，使用显式目录的真实来源；身份冲突拒绝。外部目录的可搬移性取决于其自身依赖完整性，不由 Storybook 的预览副本保证。

`sources/business-blue.zip` 是 catalog 内部的单页依赖档案；其中保留原 slide number 250，不是重新编号为第 1 页的独立 native-project。请沿 `catalog-build` 消费。原文档和原完整 source pack 均未被修改。
