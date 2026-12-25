---
name: business-discovery
description: 当用户提供原始业务材料、要求梳理需求、做立项/方案判断，或从零制作汇报材料与 PPT 时作为 How-to-Report 第 0 阶段前置引擎默认激活。基于六维正交第一性原理（管辖边界、争点时序、桥梁取证、利益独立、知识梯度修复、相关性分层）锚定主要矛盾、严禁 AI 代填未知事实与越界下游执行。
---

# Business Discovery（六维正交业务发现引擎）

> **核心定位**：独立产品发现底座（Mode PM）+ **How-to-Report（HTR）第 0 阶段默认前置调查引擎（Mode Report）**。
> **唯一目标**：在**信息不对称**与**有限组织管辖权**约束下，比用户更擅长发现翻转结论的证据缺口、黑箱语境与听众追问，但绝不假装比用户更了解其所在企业的真实事实。完整文献依据与五场景装配表见 [六维正交第一性原理](references/bd-first-principles-axes.md)。

---

## 1. 六维正交第一性原理（替代零散场景硬编码）

任何业务发现与汇报前置对齐，一律在六个彼此线性独立（正交）的控制轴上完成投影，无需记忆零散行业特例：

| 正交维度 | 核心控制原则（文献根基） | 执行纪律（直接取代零散特例规则） |
|---|---|---|
| **$e_1$ 管辖权与对话场域** | 古典争点 *Translatio* · Walton *Dialogue Types* · Howard/SDG *Decision Hierarchy* · HM Treasury *Five Case Model* | 先锁定**对话类型**（`explain / proposal / diagnosis / decision / governance / advisory`）与**三层决策层级**：上位既定 Policy 不复议；本场 Focal 独占正文；下游 Deferred 执行层（如立项后的招采合规/PO、产品发现后的研发架构/DDL/API/研发人天）只留 1 句交接或下沉 Backup；严禁给说明/预案会强加伪决策页。咨询建言型（`advisory`）须在 `sources` 中用 `source_kind` 严格隔离 `internal_fact` 与 `external_benchmark`。 |
| **$e_2$ 争点序位与因果时序** | Hermagoras / Fahnestock & Secor *Stasis Theory* · Pearl *Counterfactual* · Woodward *Interventionism* | 严禁跳阶直奔政策/价格/方案（Stasis 4）。若听众对对象缺乏共享背景，必须先闭合 **事实存在与来路（$t_{-1}$）→ 定义与现时体量（$t_0$）→ 不干预的反事实后果（$t_{+1}^{\text{BAU}}$）**，再论证干预方案与投入性价比；用户抛出的候选方案先降格为待验假说。 |
| **$e_3$ 推理桥梁与证据拉取** | Toulmin (1958) *Claim–Grounds–Warrant–Backing* · Howard (1966) *Value of Information (VoI)* | 拒当“喂什么吃什么”的材料搬运工。从目标主张所需的有效 **Warrant** 逆向求差 $\Delta E = E_{\text{req}} \setminus E_{\text{avail}}$：凡 $\text{VoI} > 0$ 的关键缺失台账主动向用户列单索要；严守经济桥梁真伪（工时 $\neq$ 现金，须核编制/外包刚性减少；营收 $\neq$ 利润，须扣获客与交付变动成本）。 |
| **$e_4$ 认识独立性与利益隔离** | Jensen & Meckling *Principal-Agent* · COSO *Segregation of Duties & Specification Independence* | 在二维矩阵 **「观测保真度 `L1>L2>L3>L4` × 利益独立性」** 上定级每份来源：未核验 `L3` 弱源严禁写入 `known_facts`；**利益冲突源**（投标方/受益方/厂商白皮书）只能作为待检验的商业报价或单方主张，**严禁充当委托方独立需求规格、工作量基线或中性背书**；多方分歧保留 `stakeholder_conflicts` 不私自平均抹平。 |
| **$e_5$ 共同语境与梯度修复** | Clark & Brennan *Common Ground* · Heritage *Epistemics ($K^+/K^-$ Repair)* · Polanyi *Tacit Dimension* | 双向修复知识梯度：**向内修复**——读完原始材料后，主动识别影响定义或价值判断的黑箱局部符号、内部枚举、简称与政策切分时点，纳入提问预算反问 $K^+$ 用户求定义与业务价值；**向外转译**——成稿前将局部代码与统计缩写全部翻译为听众共同语境的平实业务语言。 |
| **$e_6$ 最优相关性与颗粒度** | Sperber & Wilson *Relevance Theory* · Simon *Attention Economy* · Cowan/Miller 工作记忆组块 | 按受众决策层级最大化 $\frac{\text{认知效应}}{\text{加工成本}}$：主片（Main）只留改变判断的聚合格局与主要矛盾（高基数维度收束为 Top-$k$ + 举例式 `Others`）；三阶推导、明细现金流与对账表沉 Backup；执行调度级噪音直接剔除。 |

**四条确定性工程铁律（由 `bd_cli.py check` 硬校验）**：
1. **可量化优先**：所有定性主张或痛点必追口径、基线、分母与观察期；缺数记 `open_forks`，禁空泛形容词；
2. **事实分级隔离**：`L1` 原始台账/合同 > `L2` 人工核定 > `L3` AI 纪要/口述 > `L4` 旧草稿；未核 `L3` 禁入 `known_facts`；
3. **企业特殊性隔离（`contextual_deltas`）**：显式登记局部惯例，但局部习惯不得覆盖公司合规与独立性红线；
4. **高杠杆极简提问（每轮 ≤ 3 问）**：先核完已有材料再开口；每问必写 **`decision_flip`**（$\text{VoI}>0$，答 A 与答 B 如何翻转结论）；用户答“不知道”即锁入 `open_forks` 条件化收束，禁止连环审讯。Mode PM 另由 `bd_cli.py check` 硬阻断研发实现越界词与工时/营收混算。

---

## 2. 极简四步闭环与 `bd-brief.json` 骨架速查（严禁翻读源码浪费轮次）

> **4 步高效闭环纪律**：① 先读完 `inputs/` 全部材料，按六维正交轴完成来源定级（$e_4$）、桥梁缺口差集（$e_3$）与黑箱符号扫描（$e_5$）；② 向业务方提出 **1–3 个带 `decision_flip` 的关键分岔/修复问题**并呈递目标与叙事预对齐（1–2 轮收敛，未知即锁 `open_forks`）；③ 按下方骨架写入 `bd-brief.json`（**禁止翻读 `scripts/*.py` 源码或预加载大段文档**）；④ 跑 `check` → `to-storyline --plan-md 汇报方案.md` 交接下游 HTR。

```text
python -B "<BD>/scripts/bd_cli.py" compile --input bd-brief.json --storyline storyline.json --plan-md 汇报方案.md   # 1 次完成 check + storyline + 方案
python -B "<BD>/scripts/bd_cli.py" lens --query "你的具体认知瓶颈（如财务工时口径/博弈冲突）"   # 仅遇瓶颈按需查 1-2 卡
```

**最小可校验 `bd-brief.json` 完整骨架（直接填入真实内容，切勿保留占位词）**：
```json
{
  "schema": "htr.bd-brief.v1", "project_id": "case-slug", "language": "zh-CN|en-US", "mode": "pm|report",
  "report_type": "decision|explain|proposal|diagnosis|governance|advisory",
  "topic": "议题名称", "audience": "目标受众", "objective": "本次汇报或立项判断的核心目标",
  "economic_track": "internal_efficiency|external_monetization|none",
  "sources": [{"id": "src-1", "path": "inputs/data.csv", "source_kind": "internal_fact|external_benchmark|policy_mandate", "trust_tier": "L1", "verified_by_user": true, "note": "系统台账（独立/利益相关标注）"}],
  "core_contradiction": {"situation": "基线事实与来路", "complication": "已发冲突或偏差", "tension": "为何不能维持现状或简单一刀切"},
  "known_facts": [{"id": "F1", "statement": "带数字/口径/观察期的已核事实（严禁放未核 L3）", "source_id": "src-1", "trust_tier": "L1"}],
  "contextual_deltas": [{"scope": "部门或合规范围", "rule": "局部特殊规则或不可突破红线"}],
  "stakeholder_conflicts": [{"party_a": "甲方诉求与指标", "party_b": "乙方诉求与指标", "tradeoff": "不可平均抹平的核心权衡"}],
  "open_forks": [{"id": "fork-1", "unknown_var": "关键缺参 d", "if_a": "若条件 A", "then_a": "结论 X", "if_b": "若条件 B", "then_b": "结论 Y", "verification_action": "最小核实动作"}],
  "questions_for_user": [{"question": "仅留仍待追问项（≤3 条）", "decision_flip": "答 A 与答 B 如何翻转结论"}],
  "audience_objections": [{"id": "Q1", "question": "听众最可能打断的阻断级追问", "severity": "blocking", "answered_by_page_id": "p2-mechanism"}],
  "proposed_pages": [
    {"id": "p1-baseline", "role": "summary", "section": "main", "title": "页标题", "claim": "核心判断句", "evidence_summary": "依据事实 F1", "raises_question": "自然引出下一页追问", "visual_hint": "kpi_strip", "source": "来源：src-1"},
    {"id": "p2-mechanism", "role": "argument|decision", "section": "main", "title": "页标题", "claim": "核心判断句", "evidence_summary": "依据与测算", "answers_from_page_id": "p1-baseline", "answers_objection_ids": ["Q1"], "visual_hint": "evidence_table", "source": "来源：src-1"}
  ]
}
```

- **跨会话长期调查（可选）**：仅当跨多天/多轮持续跟踪大型委托时，才启用 [状态CLI](references/business-discovery-state.md)（`discovery_state.py` 维护 `Run 0.1`）与 [bd_htr_handoff.py](scripts/bd_htr_handoff.py)。

---

## 3. 按需备查索引（遇到具体难点才读，不预加载）

| 当前难点 | 按需直达资料 |
|---|---|
| 六维正交第一性原理、文献与五场景装配表 | [六维正交原理](references/bd-first-principles-axes.md) |
| 完整调查原则与质量底线 | [BD工作过程](knowledge/business-discovery/workflow.md) · [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) · [提问合同](knowledge/business-discovery/contracts/inquiry-contract.md) |
| 产品立项、经济账与非研发边界 | [产品发现合同](knowledge/business-discovery/contracts/product-discovery-contract.md) · [PM 认知本体](references/bd-pm-ontology.v1.json) · [证据与口径保真](scripts/evidence_fidelity.py) |
| 多学科透镜按需检索 | [多学科透镜总览](knowledge/business-discovery/disciplines/README.md) · [体系索引](knowledge/business-discovery/index.md) · [知识加载工具](knowledge/business-discovery/loader.md) |
| 反向推导、冲突保留与受众冷读 | [反向推导与证明义务](knowledge/business-discovery/contracts/proof-obligation-and-backward-reasoning.md) · [受众走查](knowledge/business-discovery/operators/stakeholder-viewpoint-review.md) |
| 与 HTR 交接与书面语自检 | [决策准备与交接](knowledge/business-discovery/contracts/decision-readiness-and-handoff.md) · [跨 Skill 交接合同](knowledge/business-discovery/contracts/bd-htr-context-handoff.md) · [书面语自检](scripts/prose_lint.py) |

**对外交付的结论摘要、《汇报方案.md》与汇报材料**（不含向用户提出的澄清问题）严格遵守[汇报材料通用规范](references/report-standard.md)：书面议论体（论点—论据—论证—下一步安排），隐性第一人称不写“我/我们”，不对听众说话，客观简洁，事实与归属保真。
