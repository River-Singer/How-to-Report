# 年度运维预算申请

[打开预算评审汇报](brief.pptx)。评审组在同一页可以看到本次申请的范围、供应方估算的状态，以及经办人接下来如何处理新主体接入。页面中的数字和单位可在 PowerPoint 中编辑。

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

## 重做评审汇报

汇报人把会上的申请、支持金额的材料、需要核清的合同和授权条件写入[业务作者稿](report-draft.json)。稿件声明文字、表格、分区与来源。复制本目录到包外后运行以下命令，先绑定模型版本，再计算排版并导出。

```powershell
$engine = 'D:/skills/how-to-report/scripts/report_engine.py'
python $engine report-author --run ./run --model argument.json --model decision.json --model process.json --input report-draft.json --output brief-author.json
python $engine build --for-audience --input brief-author.json --geometry-policy computed --output brief-build --pptx my-brief.pptx
```

## 备查业务关系

要核对办理顺序、选项和论证前提时，可回看[九页逻辑对照的编排](edition.json)。它沿同一 Run 展开各模型，逐项标明关系方向和引文位置。

```powershell
python $engine logic-author --run ./run --model process.json --model decision.json --model argument.json --edition edition.json --output all-author.json
python $engine build --input all-author.json --geometry-policy computed --output all-build --pptx all.pptx
```

0.20.8 的[两页逻辑视图编排](brief.json)也可用 `logic-author` 重放。其标题和内容保留该历史版本。
