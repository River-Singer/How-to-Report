# IT Service Management（ITSM）：识别运维服务范围与成本动因

本模块将 IT 服务管理概念用于业务发现。它不是完整 ITIL 实施手册，也不替代企业现有运维流程和服务目录。

## 1. 为什么不能只用“工单数量”衡量运维工作量

运维服务通常同时包含：

- 按事件或请求发生的工作；
- 周期性、预防性和计划性工作；
- 固定保障能力，如监控、值守、容量和安全服务；
- 变更、发布和升级；
- 持续改进、问题根因治理和知识维护。

工单数量只覆盖其中一部分。固定 SLA、服务窗口、响应等级和保障容量可能产生固定成本，即使某段时间工单很少也不代表没有服务投入。

## 2. 常见服务实践及其调查价值

| 服务实践 | 主要关注 | BD 可调查的材料 |
|---|---|---|
| Incident Management | 恢复受中断的服务 | 事件数量、严重等级、响应/恢复时间、重复事件 |
| Problem Management | 识别和处理事件根因 | 根因分析、已知错误、重复故障、永久修复 |
| Service Request Management | 处理标准服务请求 | 请求类型、数量、处理时长、自动化比例 |
| Monitoring & Event Management | 监控和事件识别 | 监控覆盖、告警、误报、响应与升级 |
| Change Enablement | 控制服务和产品变更风险 | 变更类型、审批、失败率、回退和影响 |
| Release / Deployment Management | 规划和交付版本 | 发布频率、发布窗口、部署失败、回退 |
| Service Level Management | 定义、监测服务目标 | SLA、服务时间、可用性、响应和恢复要求 |
| Capacity Management | 确保服务容量满足需求 | 资源趋势、峰值、增长预测、容量风险 |

## 3. 从服务目录到成本动因

建议先确认服务范围，再识别每项服务的资源和成本动因：

- 服务活动：做了什么？
- 触发条件：为什么发生？
- 需求数量：发生多少次、覆盖多少系统或用户？
- 复杂度：不同工作是否需要不同技能和工时？
- 服务等级：响应时间、服务窗口和保障水平是什么？
- 结果：是否恢复服务、消除根因、完成变更或达到 SLA？

## 4. 运维预算分析的关键边界

- Incident 与 Problem 不应混为一类；重复事件可能意味着根因治理不足。
- 变更与日常维护应区分；变更工作量需要有业务路线图、批准状态或明确假设。
- SLA 的固定保障能力不能简单按工单量估算。
- 工单数量不等于人天；需要工作类型、复杂度、实际工时和记录口径。
- 事件减少可能来自系统改进，也可能来自报告不足或统计口径变化；需要核实。
- 供应商工作量不自动等于必要工作量；应检查是否可通过修复、自动化或内部能力替代。

## 5. 参考资料

- PeopleCert, ITIL 4 Practitioner: Incident Management：https://www.peoplecert.org/browse-certifications/it-governance-and-service-management/ITIL-1/itil4-practices-incident-management-3684
- PeopleCert, ITIL 4 Practitioner: Problem Management：https://www.peoplecert.org/browse-certifications/it-governance-and-service-management/ITIL-1/itil4-practices-problem-management-3688
- PeopleCert, ITIL 4 Practitioner: Change Enablement：https://www.peoplecert.org/browse-certifications/it-governance-and-service-management/ITIL-1/itil-4-practitioner-change-enablement-3794

这些来源用于识别服务管理实践，不构成企业内部 SLA、服务目录或合同范围的证据。

## 与成本和采购的关系

先理解实际服务及其工作关系，不能由采购名称预设其本质。本篇概念无需先读采购经济性；[管理会计](management-accounting.md)用于后续成本动因和估算，[采购经济性](procurement-economics.md)用于交付方式与合同评价，[运维预算样例](../scenarios/it-operations-budget.md)演示服务认识如何支持特定判断。它们在 catalog 中是 related，需要时显式加载。
