# 中英德混排实测测字误差表（Multilingual Text-Width Empirical Calibration）

- **校准日期**：2026-12-09（HTR v0.37 Batch 3）
- **实测环境**：Windows 桌面原生 TTF 字库（`msyh.ttc` / `msyhbd.ttc` 微软雅黑、`calibri.ttf` / `calibrib.ttf`、`arial.ttf`），通过真实字形 advance 长度（`PIL.ImageFont.getlength`）对比 HTR 引擎的 PLE 布局估算（`presentation_typography.py`）与 SVG 积木估算（`presentation_ui_diagrams.text_width`）。

## 1. 校准前暴露的根因

原 `presentation_ui_diagrams.text_width()` 存在两处系统性偏差：
1. **德语变音符与欧洲拉丁字符误判为全角汉字**：`ord(ch) < 128` 以外一律按 `1.0 × size` 计宽，导致德语高频字符 `ä / ö / ü / ß / Ä / Ö / Ü` 与货币符 `€` 被按全角中文算宽，德文复合长词（如 `Qualitätssicherung`、`Geschäftsführung`）偏大 **+27.6% ~ +29.7%**。
2. **窄拉丁字母未分层**：`i / l / j / f / r / t` 与宽字母 `m / w` 混用统一 `0.55`，导致纯英文/纯德文卡片标题过早截断（`…`）或折行过多，右侧留出多余空白。

## 2. 校准后分组宽系数（零负溢出安全口径）

在 `presentation_ui_diagrams.text_width()` 中采用 6 档比例宽系数（兼顾微软雅黑、Arial 与 Calibri 跨字体回退不溢出）：
- 极窄字符（` .,:;|!'()[]{}iljI`）：`0.31 × size`
- 较窄字符（`frt-/\\`）：`0.42 × size`
- 常规小写拉丁（含 Latin-1 / Extended-A 德语变音 `0x00C0..0x024F`）：`0.54 × size`
- 大写拉丁 / 数字 / 符号（`€×±≤≥–—`）：`0.62 × size`
- 宽字符（`mwMW@%`）：`0.86 × size`
- 中日韩全角字符：`1.00 × size`；粗体乘数：`1.05`

## 3. 13 组实测样本：校准前 vs 校准后误差对照表

| 样本类别 | 字号/字重 | 实测字库 | TTF 实测 (px) | 旧 `SVG_tw` 误差 | 新 `SVG_tw` (px) | 新 `SVG_tw` 误差 | 结论 |
|---|---:|---|---:|---:|---:|---:|---|
| 纯中文正文（ZH_body） | 14px / 400 | Microsoft YaHei | 336.0 | +0.0% | 336.0 | **+0.0%** | 像素级精准 |
| 纯中文粗体标题（ZH_bold） | 18px / 700 | YaHei Bold | 360.0 | +5.0% | 378.0 | **+5.0%** | 安全余量 |
| 纯英文正文（EN_body） | 14px / 400 | Calibri | 377.0 | +24.4% | 442.4 | **+17.3%** | 误截断显著收窄，兼容 Arial 回退 |
| 纯英文粗体（EN_bold） | 18px / 700 | Calibri Bold | 388.0 | +26.4% | 454.7 | **+17.2%** | 误截断收窄 9.2pp |
| 纯英文正文（EN_arial） | 14px / 400 | Arial | 424.0 | — | 442.4 | **+4.3%** | 安全不裁切 |
| 德文复合词（DE_compound） | 14px / 400 | Calibri | 388.0 | +27.6% | 451.9 | **+16.5%** | 误差压降 11.1pp |
| 德文变音粗体（DE_umlaut_bold） | 16px / 700 | Calibri Bold | 507.0 | +29.7% | 579.1 | **+14.2%** | **误差腰斩（-15.5pp）** |
| 德文超长复合词（DE_long_word） | 14px / 400 | Calibri | 362.0 | +27.8% | 422.4 | **+16.7%** | 误差压降 11.1pp |
| 中英混排（MIX_ZH_EN） | 14px / 400 | Microsoft YaHei | 448.0 | +1.1% | 442.5 | **-1.2%** | 误差 ≤2% |
| 中德混排（MIX_ZH_DE） | 14px / 400 | Microsoft YaHei | 448.0 | +2.2% | 436.7 | **-2.5%** | 误差 ≤3% |
| 中英德数字粗体（MIX_BOLD） | 16px / 700 | YaHei Bold | 505.0 | +3.6% | 519.5 | **+2.9%** | 误差 <3% |
| 数字与单位混排（NUM_UNIT） | 14px / 400 | Microsoft YaHei | 403.0 | +2.0% | 419.9 | **+4.2%** | 安全精准 |
| 长 URL（URL_LONG） | 12px / 400 | Calibri | 333.0 | +14.4% | 344.9 | **+3.6%** | 误差压降 10.8pp |

## 4. PowerPoint 16.0 COM 真机多语言与长 URL 实测核验表（Phase 2.3）

- **实测环境**：Windows 本机 **Microsoft PowerPoint 16.0 COM**（真机排版读取 `TextFrame.TextRange.BoundWidth` / `Lines().Count` 与 `HasText` 溢出状态），对比 `text_measure.wrap_text()`（Phase 2.3 新增日文平假名/片假名孤字与禁则保护、半角片假名 `0xFF61..0xFF9F` 系数 `0.54` 及长 URL 协议头原子化与分隔符折行）。
- **验证样本**：6 组覆盖中/英/德复合词/日文混排/日文半角片假名/长 URL，单卡宽度约束 `420px`（`Calibri` / `Microsoft YaHei`）。

| 样本类别 | 实测字体 / 字号 | 预测行数 vs PP 实测行数 | 预测最大行宽 (px) | PP 实测最大行宽 (px) | 宽误差 | 真机溢出 | 结论 |
|---|---|---:|---:|---:|---:|---|---|
| 中文正文（`ZH_BODY`） | Microsoft YaHei / 18.67px | 2 / 2 | 415.5 | 397.5 | **+4.5%** | 否 | 行数一致，安全正余量 |
| 英文正文（`EN_BODY`） | Calibri / 18.67px | 2 / 2 | 341.1 | 328.3 | **+3.9%** | 否 | 行数一致，误差 <4% |
| 德语复合词（`DE_COMPOUND`） | Calibri / 18.67px | 2 / 2 | 392.8 | 377.7 | **+4.0%** | 否 | 行数一致，变音符零裁切 |
| 日文混排（`JA_MIXED`） | Microsoft YaHei / 18.67px | 2 / 2 | 415.5 | 397.5 | **+4.5%** | 否 | 假名/汉字零孤字断行 |
| 日文半角片假名（`JA_HALF_KANA`） | Microsoft YaHei / 18.67px | 2 / 2 | 416.1 | 401.3 | **+3.7%** | 否 | 半角系数校准零溢行 |
| 超长 URL（`LONG_URL`） | Calibri / 16.0px | 2 / 2 | 411.2 | 388.4 | **+5.9%** | 否 | 协议头不断裂，双行平衡折行 |

> **使用边界**：当页面为纯英/纯德且目标母版强制使用宽体字体（如 Verdana / VW Head）时，应在卡片内保留至少 `12px` 右内边距以吸收字体族差异。
