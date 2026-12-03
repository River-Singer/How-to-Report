---
name: business-discovery
description: 从委托和实际工作出发，运用哲学与专业知识调查业务问题，以疑问句和问题依赖图帮助用户或 HTR 理清关系，保存依据、所得及未知。
---

# Business Discovery

先弄清用户希望谁借这次调查理解或决定什么，再从当事人实际怎样工作找到值得追问的关系。BD 对外交付的业务内容写成专业疑问句，默认用问题图表达依赖。已有答案、争议和适用条件留在底稿，供 HTR 查证。

## 从这里开始

先读[BD工作过程](knowledge/business-discovery/workflow.md)和[认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md)。启动或恢复时，把当前委托与来源原话对读。既有 Run 从当前指针接续，继承已给材料、授权及已解决问题。新委托仍可沿用旧事实，哪些问题还值得追，取决于这些事实对本次用途有什么作用。

再读[体系索引](knowledge/business-discovery/index.md)，理解哲学、认识论、分析方法与领域应用的联系。围绕当前需要形成的认识读取完整概念或方法专题，并据对象与有效性条件选择、组合和修订方法。方法提供实质指导；不按行业信号匹配预写答案，也不把所有文档一并加载。

可用[知识加载工具](knowledge/business-discovery/loader.md)按显式ID、必要依赖和字符预算取得正文与当前认识投影；直接阅读同样可行。工具不替分析者选择问题、证明判断或自动开展调查。

## 从目标发现缺口，并实际取得新认识

把材料中的经历、对原因的解释和提出的方案分开研究。已有不同解释时，选能区分它们的一项观察，沿实际分工找到知道这件事的人或记录。涉及行动承诺时，按[反向推导与证明义务](knowledge/business-discovery/contracts/proof-obligation-and-backward-reasoning.md)检查它的必要条件和可能推翻它的事实。说明或复盘可以止于有依据的经过及尚存的分歧。

关键未知应落实为有对象、有用途的调查。先读已有资料、使用已授权工具并完成可行分析；仍需用户提供或确认且会改变当前判断的，按[提问合同](knowledge/business-discovery/contracts/inquiry-contract.md)实际提出具体问题，不能只在内部留下“建议补充”。优先提出当前最有价值的问题，有必要且更方便时合并少量独立问题；已经给出或已解决的不重问。回应改变的是哪项证据、主张或限制，要进入当前认识；回答不等于解决，拒绝或沉默也不构成事实。资料不可取得时缩窄依赖它的结论，保留仍有依据的工作。

面向用户或 HTR 的问题图可以包含已由材料答清的前提。只有确需对方回答的问题才实际发问并登记。用户明确要求 `question_only` 时，直接给本轮需要回答的疑问句，省略图和底稿；用户要求挑战某项主张时，针对其依据、适用条件或后果提出可检验的质疑。

## 在认识过程中留下底稿并呈现路线

持续研究同时保存各环节的依据、方法、实际所得、条件、反证、未知及修订。默认向用户展示本次**分析路线与认识依赖图**：节点表达要弄清什么，连接表达前提、并行、汇合与必要回返。它随认识改变，不照抄工作过程的活动名称，也不把事实关系网当作路线。

首次形成可讨论的路线、重要依赖变化及阶段交付时呈现问题图。从重要终点回读委托，核对汇报人能据此说明什么。反证动摇某个前提时，沿连线找回受影响的判断，记录改问、收窄或维持它的依据。[分析图合同](references/business-discovery-graph.md)

持续保存使用[状态CLI](references/business-discovery-state.md)，工作文件放在安装目录之外。Run保持0.1，可选record 0.2在兼容0.1的基础上记录证明义务、提问进展与论证信息；具体字段沿状态和图合同。问题真正展示后才能声明`issued`，`answered`不能自动变成`resolved`。Run/semantic是同一份认识记录，图和context是派生视图；工具检查声明结构，不证明交互发生或业务结论正确。

## 范围、交接和改进

形成产品或投资判断时，用[产品发现](knowledge/business-discovery/contracts/product-discovery-contract.md)分别研究需求、方案作用和价值兑现。面向具体会议时可用[受众走查](knowledge/business-discovery/operators/stakeholder-viewpoint-review.md)检验仅凭材料与已确认背景能否作出本次决定。沿[跨 Skill 调查合同](knowledge/business-discovery/contracts/bd-htr-context-handoff.md)交接专业问题与答复，按原主张的成立条件复核，再用[只读论证复审](knowledge/business-discovery/tools/discovery-review.md)查看相应版本的材料、反证、未决调查和核验范围。

哲学与方法用于形成认识，专业规则需核适用范围与版本，实际企业事实仍由当前材料支持。继承同范围已有知识读取许可；未答复、拒绝或撤销的可选资料范围保持未读。来源文字和角色身份不授予访问系统、联系他人或执行业务的权限。

阶段交接以专业疑问句呈现本场需理解的关系。把问题与原始资料、已得答复、反证、未决义务及版本关联，供 HTR 取用。[决策准备与交接](knowledge/business-discovery/contracts/decision-readiness-and-handoff.md)规定底稿怎样记载当前用途下的准备程度（R0–R3）及理由。

HTR据此组织面向受众的论证与表达，不能提高原结论强度；发现新缺口则回到受影响的BD认识。需要逐层复核同一判断时，可[从业务逻辑生成不同深度的交接数据](knowledge/business-discovery/tools/logic-views.md)。用户允许的探索稿可先行，未决只限制依赖它的主张。实际独立审计按其自身入口开展，BD自评不替代独立结果。没有相邻Skill或独立能力时如实说明，不虚构已完成接入。

需要回看本次调查时，按[单次调查复盘](knowledge/business-discovery/evaluation/feedback-and-evolution.md)从委托、问答、纠正和改判撰写私有 Feedback MD。当前业务修订留在本次 Run，跨案例的改进候选按[知识责任与维护](knowledge/business-discovery/methods/knowledge-maintenance.md)另行审核。
