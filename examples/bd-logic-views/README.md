# 年度运维预算的三种读法

一份服务清单列明 72 万元基础运维，一份询价估算另外 2 万元。新主体能否沿用现有服务，双方尚未确认。材料、项目和金额均为虚构，用于重放工程功能。

同一份 [Run](run/run.json) 登记了[业务事实](run/service.md)与[带版本的关系](run/semantic.json)。三个选择文件分别回答办理过程如何衔接、两种安排如何取舍、现有证据如何支持预算建议。每个模型都有三种阅读深度，按需选用。

将本目录复制到安装包外的工作目录，使用安装的独立 BD 或 HTR 运行。下例以 PowerShell 表示。

```powershell
$skill = 'D:/skills/business-discovery'
python "$skill/scripts/discovery_review.py" ./run --logic-view process.json --depth executive
python "$skill/scripts/discovery_review.py" ./run --logic-view decision.json --depth analytical
python "$skill/scripts/discovery_review.py" ./run --logic-view argument.json --depth evidence
```

不指定 `--depth` 时可并列比较同一模型的三种读法。预算论证的精简视图仍交代 2 万元的条件；备查视图还可顺着 `service-sheet@1` 的不同定位，核对现行服务、估算和待核条款。文件中的指纹固定了此版演示。若自行修改记录，先按本场材料复核，再从 `discovery_state.py inspect` 更新选择中的基线，保留新修订。
