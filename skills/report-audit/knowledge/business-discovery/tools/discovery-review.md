# discovery_review.py：只读论证查看工具

该工具把现有 Run 中已记录的 Claim、Argument、Proof Obligation、Finding/Hypothesis/Unknown、Source/Artifact、精确 Check、核验范围和冲突处置投影成可读报告，便于检查结论究竟依据什么、哪些条件/范围被记录、还有哪些问题未解决。

它不调用模型、不生成新推理、不读取并内联来源正文、不修改 Run、不评定事实真伪或业务准备度。报告中的 `review_prompts` 只是记录完整性提示，不是审计结论。

## 命令

在已安装 Skill 的实际目录执行，`RUN` 必须替换为当前有效 Run：

```bash
python <SKILL>/scripts/discovery_review.py <RUN>
python <SKILL>/scripts/discovery_review.py <RUN> --format json
python <SKILL>/scripts/discovery_review.py <RUN> --ref claim-001@2
python <SKILL>/scripts/discovery_review.py <RUN> --ref claim-001@2 --ref obligation-004@1 --format json
```

- 省略 `--ref` 会从当前 semantic 文件的全部节点版本展开，包括其中保留的历史修订。
- 指定版本时，以这些精确对象为起点。对所选 claim，另外纳入 `inquiry.subject_refs` 明确指向该版本的全部调查修订。早期义务只写了 uses 却没有标明调查对象，可用第二个 `--ref` 明选。
- 随后沿对象登记的 uses、record 引用及语义连线展开，包括论证指向的结论、关系的两端，以及任务的输入、前置与结果。其他引用这些对象的下游节点不自动纳入。`selection.included_refs` 列出实际查看范围。
- 默认输出 Markdown；`--format json` 输出机器可读 JSON。
- 来源和产物显示精确引用、登记的文件名/定位、内容哈希、采用的版本和针对该版本的核验记录。底层 Snapshot 会读取校验所需的本地字节，报告只呈现元数据。

## 输出边界

- Run 必须通过现有结构/引用校验，否则工具报错，不输出半份报告。
- `verification_scope` 和 `verification_dispositions` 原样保留；若核验只覆盖样本/期间/主体，不能将 `verified` 外推为全局事实。
- 精确 Check 展示目标版本、状态、方法、范围和 detail_ref；存在 Check 不等于实质审计已完成。
- 记录缺少方法、范围、限定、反面引用或关键质疑时，只提示“未记录/请确认”，不擅自补齐。
- 每项核验都绑定被查版本，历史修订保留自己的状态和依据。报告并列历史修订时，读者可以依据检查点与精确引用辨认实际采用的版本。

Run 和输入文件在读取期间若发生变化，现有 Snapshot 稳定性检查会报错；重新 inspect 后再执行。该工具只读，不改变任何 State、Source、Checkpoint 或选择状态。
