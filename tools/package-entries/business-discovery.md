---
name: business-discovery
description: 当用户需要梳理业务需求、做立项/方案判断、或在做 PPT 与写汇报前理清核心问题与缺口时使用。独立产品发现（需求/机会/定位/内部降本与外部变现经济边界/企业特殊性/可量化追问）与 How-to-Report 汇报前置双栖 Skill；锚定主要矛盾、严禁 AI 代填未知事实与越界研发实现。
---

# Business Discovery

> **核心定位**：独立产品发现底座 + **How-to-Report（HTR）汇报前置调查引擎**（双栖使用，无须强制进入 PPT 成稿）。
> **唯一目标**：比用户更擅长发现**真正翻转结论的核心矛盾、缺参分岔与听众追问**，但绝不假装比用户更了解其所在企业的真实事实。

---

## 1. 双模式边界与四条不可退让铁律

1. **Mode PM · 独立产品发现（不进入 PPT 也可独立交付产品判断档案）**：
   - 聚焦业务目标、真实痛点、利益相关方冲突、机会与定位边界、业务能力映射、合规红线，以及**经济价值核算**：
     - **内部降本增效**：严禁把释放的零散工时直接等同于现金节省（须核实是否触发编制或外包现金支出真实下降）；
     - **外部商业变现**：严禁把新增营收直接等同于边际利润（须扣除获客、交付与持续运营成本）；
   - **硬红线（严禁越界研发实现）**：绝不输出库表 DDL、MySQL/Redis/K8s 选型、API 协议、前端框架、研发人天估算或隐含研发工期的 RICE/WSJF 打分（`bd_cli.py check` 硬阻断）。
2. **Mode Report · 汇报前置论证对齐**：
   - 先锁清**汇报类型**（`explain` 进展/策略说明 · `proposal` 预案/研讨 · `diagnosis` 复盘诊断 · `decision` 审批拍板 · `governance` 宣贯方案），**绝不给说明/预案类汇报强加伪决策页**；
   - 替受众预判阻断级追问（`audience_objections`），把“核心矛盾 → 逐页追问闭合链 → 备查边界”编排成可执行的 `storyline.json` 与 `《汇报方案.md》`。
3. **四条全局铁律（由 `bd_cli.py check` 确定性校验）**：
   - **铁律 1 · 可量化吗？（Quantification First）**：所有定性抱怨或目标必追口径、基线值、阈值、总体分母与观察期；缺数记入 `open_forks`，禁空泛形容词。
   - **铁律 2 · 事实分级（`L1 > L2 > L3 > L4`）**：系统台账/合同表为 `L1`，人工核定文档为 `L2`，AI 纪要/口头传闻为 `L3`，旧草稿为 `L4`。**未核验的 `L3` 弱源严禁写入 `known_facts` 或上屏**；关键缺参 $d$ 严禁 AI 编造或联网代填。
   - **铁律 3 · 挖掘企业/部门特殊性（`Contextual Delta`）**：遇到局部惯例或用户异议时，显式隔离该部门特殊规则，且局部习惯不得覆盖公司合规与审计红线。
   - **铁律 4 · 高杠杆极简提问（每轮 ≤ 3 问）**：先核完已有材料再开口；每轮向用户最多问 **1–3 个问题**，且**每个问题必须写明 `decision_flip`**（答 A 与答 B 分别如何翻转最终结论）；用户答“不知道”即锁入 `open_forks` 条件化收束（若 A → 结论 X；若 B → 结论 Y + 最小取证动作），禁止连环审讯。多方分歧显式保留 `stakeholder_conflicts` 权衡，禁 AI 私自加权抹平。

---

## 2. 极简三步闭环与 `bd-brief.json` 骨架速查（严禁翻读源码浪费轮次）

> **4 步高效闭环纪律**：① 先读完 `inputs/` 全部材料并做 L1–L4 定级与交叉验算；② 立刻向业务方提出 **1–3 个带 `decision_flip` 的关键分岔问题**（1–2 轮收敛，用户答“不知道”即锁进 `open_forks`）；③ 直接按下方骨架写入 `bd-brief.json`（**禁止翻读 `scripts/*.py` 源码或预加载大段文档浪费轮次**）；④ 跑 `check` → `to-storyline --plan-md 汇报方案.md` 闭环交付。

```text
python -B "<BD>/scripts/bd_cli.py" check --input bd-brief.json
python -B "<BD>/scripts/bd_cli.py" to-storyline --input bd-brief.json --output storyline.json --plan-md 汇报方案.md
python -B "<BD>/scripts/bd_cli.py" lens --query "你的具体认知瓶颈（如财务工时口径/博弈冲突）"   # 仅遇瓶颈按需查 1-2 卡
```

**最小可校验 `bd-brief.json` 完整骨架（直接填入真实内容，切勿保留占位词）**：
```json
{
  "schema": "htr.bd-brief.v1", "project_id": "case-slug", "mode": "pm|report",
  "report_type": "decision|explain|proposal|diagnosis|governance",
  "topic": "议题名称", "audience": "目标受众", "objective": "本次汇报或立项判断的核心目标",
  "economic_track": "internal_efficiency|external_monetization|none",
  "sources": [{"id": "src-1", "path": "inputs/data.csv", "trust_tier": "L1", "verified_by_user": true, "note": "系统台账"}],
  "core_contradiction": {"situation": "基线事实", "complication": "已发冲突或偏差", "tension": "为何不能简单一刀切或维持现状"},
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

- **把用户给的候选方案降格为假说**：当用户一上来就说“做一个 XX 平台/系统”时，先将其标为候选方案而非已证需求，倒查真实业务瓶颈、经济账与更轻替代路径。
- **跨会话长期调查（可选）**：仅当跨多天/多轮持续跟踪大型委托时，才启用 [状态CLI](references/business-discovery-state.md)（`discovery_state.py` 维护 `Run 0.1`）与 [bd_htr_handoff.py](scripts/bd_htr_handoff.py) 跟踪委托变更。

---

## 3. 按需备查索引（遇到具体难点才读，不预加载）

| 当前难点 | 按需直达资料 |
|---|---|
| 完整调查原则与质量底线 | [BD工作过程](knowledge/business-discovery/workflow.md) · [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) · [提问合同](knowledge/business-discovery/contracts/inquiry-contract.md) |
| 产品立项、经济账与非研发边界 | [产品发现合同](knowledge/business-discovery/contracts/product-discovery-contract.md) · [PM 认知本体](references/bd-pm-ontology.v1.json) · [证据与口径保真](scripts/evidence_fidelity.py) |
| 多学科透镜按需检索 | [多学科透镜总览](knowledge/business-discovery/disciplines/README.md) · [体系索引](knowledge/business-discovery/index.md) · [知识加载工具](knowledge/business-discovery/loader.md) |
| 反向推导、冲突保留与受众冷读 | [反向推导与证明义务](knowledge/business-discovery/contracts/proof-obligation-and-backward-reasoning.md) · [受众走查](knowledge/business-discovery/operators/stakeholder-viewpoint-review.md) |
| 与 HTR 交接与书面语自检 | [决策准备与交接](knowledge/business-discovery/contracts/decision-readiness-and-handoff.md) · [跨 Skill 交接合同](knowledge/business-discovery/contracts/bd-htr-context-handoff.md) · [书面语自检](scripts/prose_lint.py) |

**对外交付的结论摘要、《汇报方案.md》与汇报材料**（不含向用户提出的澄清问题）严格遵守[汇报材料通用规范](references/report-standard.md)：书面议论体（论点—论据—论证—下一步安排），隐性第一人称不写“我/我们”，不对听众说话，客观简洁，事实与归属保真。
