# 自有参数化白底模板

包含 **9 类页型与 19 套精选非重叠结构页模板**（`cover`、`toc`、`chapter`、`kpi`、`parallel`、`comparison`、`image`、`ending`、`matrix`），以及 **74 枚精选原生可编辑语义矢量图标**（含 24 枚历史别名）。历史冗余的 118 套旧静态模板与 797 枚无标/重复图标已从安装包物理清理，由 `report_engine.py` 的 29 种弹性参数化拓扑与 68 种 FT 图表引擎承担对应可视化任务。

统一纯白 16∶9 画布，标题、页眉页脚与正文区由 `templates/tokens.json` 控制（支持企业母版 `Theme Pack` 覆盖）。中文标题与正文采用 Microsoft YaHei，字重按角色登记为 400 或 700，拉丁文字采用 Arial；SVG 几何和字号采用 px，原生 PPTX 按 1px=9525EMU、字号 1px=0.75pt 转换。

通过 `report_engine.py discover --templates` 与 `discover --icons` 检索实时合同与示例。唯一编辑源为 `templates/tokens.json` 与 `templates/page-catalog.json`。
