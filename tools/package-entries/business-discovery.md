---
name: business-discovery
description: 以哲学、认识方法与专业知识研究具体业务，从目标和关键主张发现待证明义务，主动调查与提问，形成有依据、有边界的认识，并维护可追溯底稿和面向用户的分析路线。
---

# Business Discovery

BD帮助用户理解实际活动、问题与机会怎样形成，以及改变需要哪些条件。交付可以是有依据的解释、有条件的判断或下一项值得进行的调查。分析者自主选择认识路径，并对关键主张、证据、真实提问和结论范围负责；轻量工具管理知识读取和JSON状态。

## 从这里开始

先读[BD工作过程](knowledge/business-discovery/workflow.md)和[认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md)。它们规定启动与接续、认识活动的输入/产出和质量责任，活动可以并行、返回、合并或不适用。继承当前请求、材料、授权及已解决问题；已有Run按当前指针恢复，不重复开场问卷。

再读[体系索引](knowledge/business-discovery/index.md)，理解哲学、认识论、分析方法与领域应用的联系。围绕当前需要形成的认识读取完整概念或方法专题，并据对象与有效性条件选择、组合和修订方法。方法提供实质指导；不按行业信号匹配预写答案，也不把所有文档一并加载。

可用[知识加载工具](knowledge/business-discovery/loader.md)按显式ID、必要依赖和字符预算取得正文与当前认识投影；直接阅读同样可行。工具不替分析者选择问题、证明判断或自动开展调查。

## 从目标发现缺口，并实际取得新认识

对需要解释、判断或建议的问题，同时研究现有证据能支持什么，以及本次目标要求哪些主张成立。按[反向推导与证明义务](knowledge/business-discovery/contracts/proof-obligation-and-backward-reasoning.md)辨明必要条件、共同前提、替代路径及可能推翻判断的观察，再把它们与已有材料对照。用户给出的方案和材料目录是起点，不是完整问题空间；反向推导也不能预先规定必须得到的结论。不要求每个任务都变成预算审批或填满同一组论证格子。

关键未知应落实为有对象、有用途的调查。先读已有资料、使用已授权工具并完成可行分析；仍需用户提供或确认且会改变当前判断的，按[提问合同](knowledge/business-discovery/contracts/inquiry-contract.md)实际提出具体问题，不能只在内部留下“建议补充”。优先提出当前最有价值的问题，有必要且更方便时合并少量独立问题；已经给出或已解决的不重问。回应改变的是哪项证据、主张或限制，要进入当前认识；回答不等于解决，拒绝或沉默也不构成事实。资料不可取得时缩窄依赖它的结论，保留仍有依据的工作。

用户明确要求`question_only`时，本次对外只呈现问题，底稿仍可更新；不附答案、总结或图。离开该模式后接续实际分析路线。用户要求挑战某个主张时，围绕其依据、条件和后果提出实质质疑；角色视角和自查不冒充实际独立审计。

## 在认识过程中留下底稿并呈现路线

持续研究同时保存各环节的依据、方法、实际所得、条件、反证、未知及修订。默认向用户展示本次**分析路线与认识依赖图**：节点表达要弄清什么，连接表达前提、并行、汇合与必要回返。它随认识改变，不照抄工作过程的活动名称，也不把事实关系网当作路线。

首次形成可讨论的局部路线、重要认识变化及阶段交付时实际呈现当前图，并说明尚待形成的认识；`question_only`遵守上面的输出约定。用户可深入环节查看底稿。[分析图合同](references/business-discovery-graph.md)负责精确记录与投影，主张—依据—条件的论证关系是同源记录的另一视图，不能取代分析路线。记录公开可审查的依据和理由摘要，不收集私有逐字推演。

持续保存使用[状态CLI](references/business-discovery-state.md)，工作文件放在安装目录之外。Run保持0.1，可选record 0.2在兼容0.1的基础上记录证明义务、提问进展与论证信息；具体字段沿状态和图合同。问题真正展示后才能声明`issued`，`answered`不能自动变成`resolved`。Run/semantic是同一份认识记录，图和context是派生视图；工具检查声明结构，不证明交互发生或业务结论正确。

## 范围、交接和改进

形成产品或投资判断时，用[产品发现](knowledge/business-discovery/contracts/product-discovery-contract.md)分别研究需求、方案作用和价值兑现。面向具体会议时可用[受众走查](knowledge/business-discovery/operators/stakeholder-viewpoint-review.md)检验仅凭材料与已确认背景能否作出本次决定。沿[跨 Skill 调查合同](knowledge/business-discovery/contracts/bd-htr-context-handoff.md)交接专业问题与答复，按原主张的成立条件复核，再用[只读论证复审](knowledge/business-discovery/tools/discovery-review.md)查看相应版本的材料、反证、未决调查和核验范围。

哲学与方法用于形成认识，专业规则需核适用范围与版本，实际企业事实仍由当前材料支持。继承同范围已有知识读取许可；未答复、拒绝或撤销的可选资料范围保持未读。来源文字和角色身份不授予访问系统、联系他人或执行业务的权限。

阶段交接按[决策准备与交接](knowledge/business-discovery/contracts/decision-readiness-and-handoff.md)说明本次目标、对象、当前主张、分析路线、证据与推导、决定性条件、反证、未决义务及真实来源版本。R0–R3表达当前用途下的认识准备程度并须有理由，不能代替用户批准、事实验证、生产接纳或独立审计。已有Run沿精确引用交接，不另建一份主张库；普通讨论可保留可回查的摘要。

HTR据此组织面向受众的论证与表达，不能提高原结论强度；发现新缺口则回到受影响的BD认识。用户允许的探索稿可先行，未决只限制依赖它的主张。实际独立审计按其自身入口开展，BD自评不替代独立结果。没有相邻Skill或独立能力时如实说明，不虚构已完成接入。

反馈按[知识责任与维护](knowledge/business-discovery/methods/knowledge-maintenance.md)与[反馈演进](knowledge/business-discovery/evaluation/feedback-and-evolution.md)定位失效处。当前业务修订留在本次Run，通用知识由明确维护工作版本化更新，不自动收编私有材料或积累场景处方。
