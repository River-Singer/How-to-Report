# 知识加载与当前认识接续

[体系索引](index.md) · [BD工作过程](workflow.md)

[discovery_context.py](../../scripts/discovery_context.py)是离线标准库工具。它管理知识地址、必需依赖、预算和可追溯读取；研究者仍负责判断需要理解什么，以及方法是否适合当前对象。概念正文可直接读取，工具是可选便利层，不是使用BD的强制平台。

## 真实入口

在已安装Skill中执行，SKILL替换为实际目录；RUN是安装目录之外的实际Run：

```text
python <SKILL>/scripts/discovery_context.py catalog
python <SKILL>/scripts/discovery_context.py inspect
python <SKILL>/scripts/discovery_context.py load --id workflow --budget-chars 24000
python <SKILL>/scripts/discovery_context.py load --id workflow --id cognitive-quality-contract
python <SKILL>/scripts/discovery_context.py load --id scenario-it-operations-budget
python <SKILL>/scripts/discovery_context.py load --id procurement-economics
python <SKILL>/scripts/discovery_context.py load --id it-service-management
python <SKILL>/scripts/discovery_context.py context RUN --id workflow --ref hypothesis-1@2 --budget-chars 24000
```

最后一行的引用仅示意调用形状，必须换成RUN内实际存在的精确semantic对象；不创建该对象。load/context的--id和context的--ref可以重复；context可以只读当前状态、不指定知识ID。全局--catalog PATH须放在子命令之前，用于明确选择另一个合法catalog，不会合并多个知识库。

这些 load 示例各自读取完整单元，可分别执行；不要求连续执行或拼成一份总包。`workflow` 的 requires 为空，它的操作目录可以独立阅读；首次开展实质分析仍按入口显式读 `workflow` 和 `cognitive-quality-contract`。`context` 还要计入实际Run记录，不能从纯知识示例的规模推断任意Run都能装入默认预算。

catalog只读元信息，不读取概念正文。inspect会读取所有已列正文进行字节/依赖检查并报告规模，不输出正文；它适合维护检查，不能在未授权的可选知识范围下冒充“只看目录”。load读取显式选择的单元及requires依赖，完整输出文本、实际hash与读取清单；related用于继续理解，不自动递归扩成全体系。

context在上述知识之外，给出Run当前context/focus/next及显式--ref对象的原始节点记录和精确指纹。Snapshot可能按现有验证合同读取实际依赖字节，不能据此声称这些业务资料已被模型理解。text_ref保留定位，不自动内联正文。输出明确是前沿投影，不能当作全部证据、完整历史或已经解释过的摘要。

## 如何选择材料与控制预算

先明确本次要建立的认识，在索引中理解相关概念与方法的关系，再选择完整论证单元。只读一条定义可能丢失成立条件；一次把全库塞进上下文也可能妨碍使用。需要的先修由requires声明，互相阐明的related则由当前研究选择。加载方法不等于已经应用方法，加载哲学不等于业务判断获得支持。

`requires` 只用于正文不能独立承担的必要前提。例如待证明义务依赖质量合同及其方法基础，采购经济性依赖管理会计的成本口径。`related` 是有用途的延伸：IT服务管理可独立解释服务工作，成本计量和交付模式评价分别延伸到管理会计与采购；不是先学全部采购理论才能识别事件和变更。管理会计延伸到经济金融时研究价值实现和分配，不将财务定义偷换成哲学原理。

运维预算样例只强制加载模式边界和待证明义务的闭包。管理会计、采购、ITSM、论证、调查与交接在样例末尾各有用途说明，并列为 related；分析已经承担其中某项专业责任时必须显式取得对应完整主题。拆开读取是拆分认识责任，不能把场景概要当作已读完专业论证。各操作卡同样链接原方法和适用的进一步研究；没有平行的算子知识真源。

--budget-chars计算最终JSON输出的Unicode字符数，包括正文、状态与包装；它不是模型token数，也不承诺恰好适合任何模型窗口。所有JSON输出统一为UTF-8及LF换行，字符预算与实际输出一致。预算超出时命令报错、返回非零，stdout不输出半份内容。根据需要缩小显式ID/对象集合、分次读取或增加预算，不能以截去限制、反证或文末内容来假装读取完整。

读取清单标识工具实际输出的字节；当前会话已经读过且仍可用的同版内容可以继续使用。跨会话恢复不能仅凭“以前读过”跳过关键原文。工具没有自动去重会话记忆、自动摘要或长期学习，也不证明lost in the middle已被解决。

## 状态与证据的责任

产品论证、方法选择和面向受众的复读分别可以独立加载。例如 `load --id product-discovery-contract`、`load --id domain-reasoning`、`load --id operator-stakeholder-viewpoint-review` 各自输出完整正文和所需前提。组合超过预算时分次取得，再沿当前主张关联各次输出。`tool-discovery-review` 可单独查阅 CLI 范围，精确调查依据见[论证复审](tools/discovery-review.md)。

认知state由[状态CLI](../../references/business-discovery-state.md)提交，context命令只读。投影中的重点仍来自显式前沿，不由模型自动评出“最重要事实”。先沿记录的条件、反证和来源定位取得必要材料；不要把投影中没有的对象解释为不存在。

新的资料、概念解释或任务目标改变后，沿真实认识修订原Run，再重新投影。输出包不是第二份事实库，不能在其中修改结论却保留旧权威状态。重要推断需要具体资料作为依据，知识正文与业务来源的用途分别记录。路径、字节和依赖检查只验证工程一致性，不能判定原理理解、材料真实性或推理充分。
