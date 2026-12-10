# Executive Report Plan: Enterprise Data Platform — Build vs. Buy vs. Hybrid Reuse Architectural and TCO Tradeoff Comparison

**Target Audience:** Chief Technology Officer (CTO) & Vice President of Procurement  
**Communication Objective:** Comparative architectural and Total Cost of Ownership (TCO) evaluation to align engineering sovereignty, delivery velocity, and commercial risk governance  
**Decision Horizon:** `[TBD / Verification Needed — Proposed Comparative Evaluation Window: 3–5 Years]`  
**Evidence Readiness Status:** **Pre-Baseline Conditional Assessment** — Structural tradeoffs, lifecycle cost boundaries, and decision-flip logic are established; enterprise-specific quantitative baselines, RFP terms, and accounting classifications remain `[TBD / Verification Needed]` and are governed via explicit conditional forks (`open_fork`).

---

## 1. Executive Conclusion, Decision Ask & Next-Step Arrangement

### 1.1 Executive Judgment (Claim–Evidence–Reasoning)

* **Core Thesis:** **Governed Hybrid Reuse**—procuring commodity storage, compute, and managed ingestion primitives while retaining internal ownership of open data formats, semantic modeling, and domain governance, and selectively reusing viable legacy assets—stands as the **provisional default posture** over binary Full Build or Turnkey Full Buy. This judgment remains **strictly conditional** on verified baseline economics and three binding gates: open-interface decoupling discipline, confirmed internal platform-engineering capacity, and contractual renewal/exit protections.
* **Core Evidence Basis:** Across enterprise data platforms, binary sourcing fails along opposite axes of the same structural tradeoff. **Full Build** minimizes third-party licensing exposure but converts variable spend into permanent specialized headcount, extends time-to-value, and imposes high engineering opportunity cost against revenue-generating product roadmaps. **Turnkey Full Buy** accelerates initial deployment and transfers base operational maintenance to vendors, yet exposes the enterprise to nonlinear consumption-based pricing volatility, proprietary lock-in, and asymmetric pricing power at contract renewal. **Status Quo / Incremental Remediation** avoids upfront migration disruption but risks compounding recurring operational firefighting if legacy architectural defects remain unresolved. Quantitative dollar rankings across these four postures remain `[TBD / Verification Needed]` pending verified internal cost drivers and competitive vendor quotes.
* **Decisive Reasoning & Boundary Conditions:** Neither upfront build budgets nor vendor year-one list quotes reflect decision-relevant 3–5 year TCO. Once sunk historical spend and non-avoidable committed cloud contracts are stripped out—and activity-based operational drivers, dual-run migration overlap, internal governance overhead, and contract exit costs are incorporated—sourcing economics turn on four measurable thresholds: (1) workload growth elasticity under consumption pricing, (2) availability and opportunity cost of specialized platform engineering talent, (3) genuine architectural differentiation versus commodity data plumbing, and (4) enforceability of contractual renewal caps and data-egress exit terms. If the enterprise lacks architecture-enforcement capacity to prevent multi-vendor glue sprawl, Hybrid Reuse degrades into a "worst-of-both-worlds" tax and the decision flips toward **Turnkey Full Buy** with strict contractual caps; conversely, if regulatory sovereignty or extreme compute scale makes vendor margin unsustainable and platform engineering capacity is verified, selective **Core Build** becomes superior.

### 1.2 Tiered Executive Decision Ask (Mandatory Four-Element Format)

All executive requests follow strict priority tiering—rejecting flat, equal-weight tables—and specify **Matter & Recommendation**, **Impact of Non-Decision**, **Responsible Owner**, and **Target Gate**.

#### Priority P0 — Primary Joint Authorization (Immediate Gate)
* **Matter & Recommendation:** Authorize **Governed Hybrid Reuse** as the working target architecture for scoped RFP design and pilot validation, while holding both Full Buy and Selective Build open as formal conditional alternatives until Gate-1 baseline data close. Do **not** sign multi-year turnkey platform commitments or open permanent platform-engineering headcount requisitions prior to Gate-1 verification.
* **Impact of Non-Decision / Delay:** Uncoordinated commitments risk locking multi-year commercial spend under unverified consumption assumptions (Procurement exposure) or initiating unbudgeted custom engineering before legacy cost drivers and committed cloud balances are reconciled (CTO opportunity-cost and sunk-cost exposure).
* **Responsible Owners:** CTO (architectural posture & decoupling boundary) and Procurement VP (commercial structure & RFP gating).
* **Target Gate:** `[TBD / Verification Needed — Proposed Gate 0 Alignment: T+1 Week]`.

#### Priority P1 — Supporting Verification Mandates (Required for Quantitative TCO Lock)
1. **Relevant-Cost & Activity-Based Baseline Audit**
   * **Matter & Recommendation:** Commission an Activity-Based Costing (ABC) baseline separating historical Data Ops workload logs from sunk spend, cataloging committed cloud/software obligations, and quantifying current ticket-driven maintenance effort.
   * **Impact of Non-Decision / Delay:** TCO comparisons remain non-comparable across options; legacy firefighting inefficiencies risk being extrapolated into future budgets or misattributed to platform licensing.
   * **Responsible Owners:** Data Operations / Engineering Finance Lead (jointly accountable to CTO and Finance).
   * **Target Gate:** `[TBD / Verification Needed — Proposed Gate 1: T+3 Weeks]`.
2. **Formal Accounting Policy Classification Ruling**
   * **Matter & Recommendation:** Request formal Controllership determination on OPEX vs. CAPEX classification, internal-use software capitalization eligibility, and SaaS implementation-cost treatment across Build, Buy, and Hybrid Reuse contracts.
   * **Impact of Non-Decision / Delay:** Treating engineering labor as CAPEX or SaaS fees as pure OPEX based on project labels alone risks late-stage budget reclassification and EBITDA/cash-flow variance at executive approval.
   * **Responsible Owner:** Corporate Finance / Controllership (initiated by Procurement VP).
   * **Target Gate:** `[TBD / Verification Needed — Proposed Gate 1: T+3 Weeks]`.

#### Coordination & Execution Arrangement (Next Steps)
* **Step 1 (`[TBD — Weeks 1–3]`):** Architecture Team defines explicit in-scope platform layer boundaries (ingestion, storage/open table format, compute/transformation, orchestration, governance/catalog) and drafts non-negotiable open-interface / exit criteria; Data Ops extracts `[TBD — prior 12 months]` incident, pipeline-change, and compute-consumption logs.
* **Step 2 (`[TBD — Weeks 2–5]`):** Procurement issues a structured Request for Proposal (RFP) requiring standardized apples-to-apples pricing across identical workload growth scenarios (low / base / peak), multi-year renewal-escalation caps, data-egress fee disclosures, and termination-assistance clauses.
* **Step 3 (`[TBD — Weeks 3–5]`):** CTO Engineering executes a time-boxed technical decoupling spike validating whether open table/metadata formats and existing reusable enterprise assets interoperate cleanly without excessive custom glue engineering.
* **Step 4 (`[TBD — Week 6 / Final Sourcing Gate]`):** Joint CTO, Procurement VP, and Finance review reconciles verified RFP Best-and-Final Offers (BAFO), ABC operational models, and accounting treatment against the Conditional Fork (`open_fork`) thresholds to issue the binding Build vs. Buy vs. Hybrid Reuse commitment.

---

## 2. Analytical Framework, Principal Contradiction & Evidence Structure

### 2.1 Mandate Scale & Comparability Discipline

* **Decision Scope & Boundary:**
  * **In-Scope Core Platform Layers:** Data ingestion/connectors, raw & curated storage (table format layer), batch/streaming compute & transformation, pipeline orchestration, metadata/catalog/lineage, IAM/security/compliance controls, and FinOps observability.
  * **Out-of-Scope (Excluded Unless Explicitly Added):** Downstream business-unit BI dashboards, domain-specific ML model development, and operational OLTP application databases (`[TBD / Verification Needed — confirm exact scope boundary with CTO]`).
* **Realistic Choice Set (No Strawman Alternatives):** Every comparison evaluates four genuine operational postures rather than constructing a weak foil to force a predetermined winner:
  1. **Status Quo / Incremental Remediation (Baseline Anchor):** Retain existing enterprise data infrastructure and execute targeted fixes to highest-cost recurring operational bottlenecks.
  2. **Full Build (Custom / Self-Managed Open-Source Stack):** Internally assemble, integrate, operate, and upgrade open-source and cloud-IaaS primitives across all platform layers.
  3. **Turnkey Full Buy (Commercial Managed Data Platform):** Procure an integrated commercial platform covering storage, compute, orchestration, and governance under unified vendor SLAs.
  4. **Hybrid Reuse (Composable Best-of-Breed + Open Core):** Reuse viable existing enterprise infrastructure, buy managed commodity execution layers (e.g., managed cloud compute, standard SaaS connectors), and build/own open-standard storage schemas, semantic definitions, and enterprise governance rules.
* **Strict Comparability Rules:**
  * **Identical Denominator:** All four options must be modeled over the exact same evaluation horizon (`[TBD — 3 or 5 years]`), identical projected data/query volume curves, identical availability/RPO/RTO SLA tiers, and identical regulatory/security compliance scopes.
  * **Preservation of Non-Commensurable Tradeoffs:** CTO priorities (architectural extensibility, engineering opportunity cost, operational reliability, exit optionality) and Procurement VP priorities (cash predictability, contract renewal power, vendor concentration risk, SLA recourse) operate on distinct scales and are **not** collapsed into an arbitrary single weighted score. Where goals conflict, the distribution of burden across teams is stated explicitly.

### 2.2 Principal Contradiction & Competing Hypotheses (Working Hypothesis)

> **Epistemic Status:** `Working Hypothesis — Subject to Gate-1 Empirical Verification`

* **Candidate Principal Contradiction:** The governing conflict is the **structural tension between Long-Run Architectural Sovereignty & Predictable Unit Economics** (retaining control over data formats, workloads, and marginal compute cost as volume scales) **versus Delivery Velocity, Specialized-Talent Discipline & Commercial Risk Transfer** (achieving near-term business readiness without absorbing permanent fixed platform-engineering headcount and operational failure liability).
* **Why This Contradiction Governs Secondary Disputes:** Surface disagreements over license prices, cloud spend, headcount requests, and migration timelines are downstream consequences of where the organization separates *undifferentiated data plumbing* from *differentiating enterprise capability*—and whether internal engineering maturity and commercial contracting power can actually sustain that line.
* **Competing Hypotheses Leading to Opposite Decisions:**
  1. **Hypothesis H1 (Talent-Scarcity & Time-to-Value Dominant → Favors Turnkey Full Buy):** Internal distributed-systems SRE capacity is scarce, time-to-value pressure is acute, and projected workload growth remains within predictable commercial pricing bands. Under H1, custom platform assembly delays business value and creates chronic reliability drag that outweighs vendor margins.
  2. **Hypothesis H2 (Scale-Elasticity & Lock-In Dominant → Favors Governed Hybrid Reuse or Selective Build):** High or volatile compute/data growth, strict sovereignty/residency mandates, or proprietary integration patterns cause turnkey commercial consumption pricing and renewal lock-in to dominate 3–5 year TCO. Under H2, open-standard storage and selective internal control protect long-run unit economics and commercial negotiating power.
  3. **Hypothesis H3 (Integration-Tax Failure Mode → Disqualifies Unmanaged Hybrid Reuse):** Weak architecture enforcement, fragmented vendor ownership, or incompatible legacy interfaces cause Hybrid Reuse to accumulate *both* multi-vendor licensing overhead and heavy internal glue/reconciliation engineering—making it strictly dominated by either disciplined Full Buy or cohesive Build.

#### Inquiry Dependency Map (How Upstream Evidence Constrains Downstream Selection)

```mermaid
flowchart TD
  Q1["Q1: Verified As-Is Scope, SLA Tier & Committed Spend (TBD)"]
  Q2["Q2: ABC Ops Cost Drivers & Legacy Defect Share (TBD)"]
  Q3["Q3: 3-5 Yr Workload Growth & Consumption Elasticity (TBD)"]
  Q4["Q4: Specialized Platform Talent Availability & Opportunity Cost (TBD)"]
  Q5["Q5: RFP Commercial Terms, Renewal Caps & Exit/Egress Cost (TBD)"]
  Q6["Q6: Accounting Policy Classification (OPEX vs CAPEX) (TBD)"]
  D1["Intermediate Check: Does Incremental Remediation Solve Core Pain?"]
  D2["Intermediate Check: Can Open-Interface Decoupling Hold Without Glue Tax?"]
  FINAL["Final Gate Decision: Status Quo vs Full Buy vs Hybrid Reuse vs Full Build"]

  Q1 --> Q2
  Q1 --> Q3
  Q1 --> Q5
  Q2 --> D1
  Q4 --> D2
  Q3 --> FINAL
  Q5 --> FINAL
  Q6 --> FINAL
  D1 --> FINAL
  D2 --> FINAL
```

*Dependency Rationale:* Q2 and Q4 run in parallel with Q3 and Q5 once scope and committed obligations (Q1) are fixed. Even if Q5 reveals attractive year-one vendor discounts, adverse Q3 consumption elasticity or high exit penalties still flip the final decision; similarly, even if Q2 shows high current operational spend, Q4 talent constraints may disqualify Full Build.

### 2.3 Three-Layer Financial & TCO Analytical Framework

To prevent conflating engineering estimates, commercial quotes, and accounting entries into an undifferentiated "financial comparison," economic analysis is strictly partitioned into three disciplines:

| Analytical Layer | Core Decision Question Answered | Governing Method & Enterprise Boundary |
|---|---|---|
| **1. Management Accounting (Relevant Costing & Make-or-Buy)** | Which future cash flows and constrained resources actually change across Build, Buy, Hybrid Reuse, and Status Quo? | Isolate **Incremental**, **Avoidable**, and **Opportunity** costs. Strictly exclude **Sunk Costs** (past legacy investments) and non-reducible **Committed Costs** (locked multi-year cloud/vendor minimums). Distinguish *historical spend* (irrelevant sunk cash) from *historical workload/ticket logs* (valid operational volume baseline). |
| **2. Cost Accounting (ABC & ABM Operational Drivers)** | What operational activities consume engineering and vendor resources, and can root-cause fixes eliminate recurring waste? | Map operational TCO via **Activities → Resource Pools → Cost Drivers** (connectors maintained, schema churn rate, incident severity/hours, query compute units, compliance audits, on-call coverage). Apply Activity-Based Management (ABM): test whether fixing repetitive legacy pipeline defects reduces ongoing cost more effectively than full platform replacement. Do not fabricate unit costs where activity volumes remain `[TBD]`. |
| **3. Financial Accounting (Recognition & Reporting Boundary)** | How are development labor, implementation fees, and subscriptions classified across OPEX, CAPEX, depreciation, and amortization? | Classification cannot be inferred from labels ("build," "upgrade," "managed service"). Treatment depends on applicable accounting standards, contract substance, identifiable asset/control criteria, and project phase. **Formal determination belongs exclusively to Finance / Controllership** (`[TBD / Verification Needed]`). |

#### Relevant-Cost Hygiene & Forecasting Rules
* **Budgeting Alignment:** Apply **Zero-Based** justification to net-new platform capabilities (avoiding inheritance of legacy inefficiency via Incremental Budgeting), **Flexible Budgeting** to consumption-priced Buy/Hybrid compute layers (modeling low / base / peak volume elasticity), and **Rolling Forecasts** post-pilot to re-baseline actual engineering velocity and query consumption.
* **No Fabricated Point Estimates:** Because workload volumes, fully loaded engineering rates, fixed standby coverage, and negotiated vendor discounts are unprovided (`[TBD / Verification Needed]`), financial outputs at this stage are strictly bounded as **driver structures, sensitivity thresholds, and scenario brackets**—never fabricated single-point dollar figures or synthetic expected-value probabilities.

### 2.4 Full-Lifecycle TCO Structure & Hidden Burden-Shifting Matrix

TCO serves as an explicit decision boundary rather than a mechanical sum; every cost element must be checked for applicability, non-duplication, and decision relevance across six lifecycle phases:

| Lifecycle Phase | Full Build | Turnkey Full Buy | Hybrid Reuse | Status Quo / Incremental Fix | Primary Burden-Shifting & `[TBD]` Inputs |
|---|---|---|---|---|---|
| **1. Acquisition & Core Setup** | High upfront engineering design, infra provisioning, security hardening (`[TBD]`) | Procurement legal/security onboarding + initial license commitment (`[TBD]`) | Moderate managed-service onboarding + open-core architecture integration (`[TBD]`) | Minimal acquisition; targeted remediation engineering (`[TBD]`) | Build shifts cash upfront into internal engineering capacity; Buy accelerates spend into contract signing. |
| **2. Transition, Migration & Dual-Run** | Extended dual-run overlap with legacy systems; high pipeline refactoring & training (`[TBD]`) | Moderate-to-high migration effort into vendor-specific dialects/workflows; vendor PS fees (`[TBD]`) | Phased incremental cutover leveraging existing reusable components (`[TBD]`) | Lowest transition disruption; zero full-platform migration (`[TBD]`) | Dual-run overlap costs are frequently omitted from vendor pitches and internal build proposals alike. |
| **3. Ongoing Ops, Fixed Standby & Variable Usage** | High fixed specialized SRE/DataOps headcount + raw cloud IaaS usage (`[TBD]`) | Lower base infra-ops headcount + **high variable consumption & seat licensing** (`[TBD]`) | Balanced cloud/managed consumption + dedicated integration & governance team (`[TBD]`) | High recurring manual firefighting & brittle-script maintenance (`[TBD]`) | Buy shifts fixed staffing burden into Finance/Procurement consumption-variance risk; Build creates rigid fixed payroll. |
| **4. Change, Upgrade, Security & Compliance** | Full internal liability for OSS version upgrades, CVEs, connector breakage, and audits (`[TBD]`) | Vendor patches core platform; enterprise still owns IAM, data access policies, and audit evidence (`[TBD]`) | Vendor handles commodity upgrades; internal team manages cross-component version compatibility (`[TBD]`) | Rising technical debt and compliance patch risk on aging stack (`[TBD]`) | Vendor SLA covers platform uptime, not enterprise data quality or regulatory access misconfiguration. |
| **5. Internal Governance, FinOps & Acceptance** | Architecture governance & internal SLA enforcement (`[TBD]`) | Heavy Procurement vendor governance + active FinOps query-spend control (`[TBD]`) | Dual requirement: strict interface governance (CTO) + multi-vendor commercial oversight (Procurement) (`[TBD]`) | Fragmented ad-hoc oversight (`[TBD]`) | Buy does not eliminate internal headcount; it shifts effort from building infrastructure to FinOps and vendor governance. |
| **6. Contract Exit, Data Egress & Decommissioning** | Minimal vendor lock-in; internal decommissioning & knowledge-transfer cost (`[TBD]`) | **High switching cost**: proprietary SQL/workflow refactoring, cloud egress, renewal cliff (`[TBD]`) | Contained exit risk **only if** open storage/table formats and portable orchestration are enforced (`[TBD]`) | Deferred replacement cost (`[TBD]`) | Exit and renewal-cliff economics are systematically underweighted unless priced explicitly at Gate 1. |

### 2.5 As-Is vs. Intervention Assumptions vs. To-Be Separation & Evidence Asymmetry

To prevent target outcomes from being presented as verified facts, three analytical accounts remain strictly separated:

1. **As-Is Baseline (Verified Facts vs. Unverified Gaps):** Current enterprise data platform architecture, legacy operational ticket load, existing committed cloud spend, and specialized platform headcount are currently unprovided (`[TBD / Verification Needed]`). No cost savings or reliability improvements may be claimed against an unmeasured baseline.
2. **Intervention Assumptions (Must Hold for Target Posture to Perform):**
   * *For Governed Hybrid Reuse:* Open table/storage formats (decoupled from proprietary query engines), single accountable platform integration owner, capped vendor count (`[TBD]`), and active FinOps chargeback/guardrails.
   * *For Turnkey Full Buy:* Negotiated multi-year renewal price-escalation ceiling (`[TBD %]`), contractual zero-penalty data export/termination assistance, and enforced query/warehouse auto-suspension policies.
   * *For Full Build:* Approved multi-year recruiting/retention budget for distributed-systems SRE talent, explicit executive tolerance for extended time-to-value (`[TBD months]`), and verified non-displacement of higher-ROI product engineering.
3. **To-Be Projected Outcomes:** Projected unit-cost trajectories, time-to-value windows, and exit-optionality gains remain conditional projections (`[TBD / Scenario Model Output]`) until Gate-1 baseline metrics and RFP BAFO terms populate the model.
4. **Evidence Asymmetry Warning:** Commercial vendors routinely supply polished Year-1 list quotes and reference case studies while under-specifying Year-3 consumption growth and refactoring exit costs; internal engineering teams conversely have stronger visibility into domain constraints while often underestimating ongoing operational patching, on-call fatigue, and hiring lead times. Missing evidence on any posture does **not** equate to inferior capability—it defines an explicit verification obligation.

---

## 3. Key Risks, Dissenting Views / Counter-Arguments & Boundary Conditions

### 3.1 Structured Debate: Executive Dissent & Rebuttal Boundaries

| Dissenting Perspective | Steel-Manned Counter-Argument | Analytical Rebuttal & Hard Boundary Condition |
|---|---|---|
| **Procurement & Ops Dissent (Anti-Hybrid "Worst-of-Both-Worlds" Critique)** | Hybrid Reuse combines multiple commercial contracts (weakening bundle discounting) with bespoke internal glue code, creating fragmented vendor accountability during outages and high hidden integration headcount. | **Partially Valid — Binding Risk:** Hybrid Reuse fails immediately without strict architectural boundaries. **Boundary Condition:** Hybrid Reuse remains viable **only if** (a) vendor count is strictly bounded, (b) open storage/metadata formats serve as the single decoupling seam, and (c) CTO designates a single internal platform integration owner. If technical spike results show excessive glue maintenance or weak governance enforcement, the recommendation concedes and pivots to **Turnkey Full Buy**. |
| **Speed-First / Core-Focus Dissent (Pro-Full-Buy Critique)** | Enterprise data infrastructure is undifferentiated plumbing. Building or integrating custom layers diverts senior engineers from customer-facing differentiation and delays delivery by quarters. | **Valid Under Constrained Scale/Talent:** When specialized engineering talent is unavailable and delivery deadlines are rigid, Full Buy captures real time-to-value. **Rebuttal:** Vendor margins and variable consumption pricing compound aggressively under high data/query growth, while proprietary workflow lock-in erodes Procurement's pricing power at Year 3–5 renewal. **Boundary Condition:** Full Buy dominates only if RFP contracts secure explicit renewal caps, predictable consumption guardrails, and verified workload elasticity stays below the `[TBD]` breakeven threshold. |
| **Sovereignty & Unit-Cost Dissent (Pro-Full-Build Critique)** | Commercial platforms extract permanent gross margin on cloud compute/storage and create unacceptable strategic dependency on external pricing roadmaps and security perimeters. | **Valid at Extreme Scale or Strict Sovereignty:** Open-source/custom platforms can achieve lower marginal unit compute cost at high steady-state scale. **Rebuttal:** Direct infrastructure savings frequently vanish once fully loaded senior SRE payroll, recruiting lead times, CVE/upgrade maintenance, and engineering opportunity cost are properly included under Relevant Costing. **Boundary Condition:** Full Build is justified only if verified talent capacity exists without starving core product delivery and 3–5 year relevant TCO beats Hybrid Reuse after accounting for opportunity cost. |
| **Capital-Discipline / ABM Dissent (Pro-Status-Quo Critique)** | Current operational pain and cost escalation may originate from unmanaged legacy pipeline defects, unindexed queries, or lack of FinOps hygiene—making any full replatforming unnecessary capital waste. | **Valid Prior Check:** Replatforming cannot cure undisciplined data engineering habits; poor governance migrated to a commercial platform amplifies consumption bills. **Boundary Condition:** The Gate-1 ABC audit must explicitly quantify the share of current Data Ops effort driven by fixable legacy defects versus structural platform limits before authorizing replatforming spend. |

### 3.2 Principal Execution Risks & Mitigation Ownership

1. **Consumption Pricing Volatility & Uncapped Spend (Buy / Hybrid):** Usage-based compute/storage models can exceed budgets rapidly under unoptimized analytical queries or AI/ML workloads. *Mitigation:* Mandatory FinOps spend caps, auto-suspend policies, and tiered volume-commitment renegotiation clauses owned jointly by CTO (technical guardrails) and Procurement VP (contractual protections).
2. **Renewal Pricing Cliff & Proprietary Lock-In (Buy):** Attractive Year-1 promotional discounts frequently reset sharply at renewal once proprietary SQL dialects, orchestrators, and governance metadata make exit prohibitively expensive. *Mitigation:* Lock multi-year renewal uplift ceilings (`[TBD % max]`), unbundled pricing visibility, and contractual termination-assistance / data-egress commitments before signature.
3. **Specialized Talent Attrition & Key-Person Fragility (Build / Hybrid):** Losing core platform architects turns custom open-source stacks into unmaintainable legacy debt. *Mitigation:* Limit internal custom build strictly to high-value differentiating seams; enforce documentation, managed-service defaults for commodity layers, and realistic staffing redundancy in TCO models.
4. **Dual-Run Migration Overrun (All Replatforming Options):** Running legacy and target platforms simultaneously stretches both cloud spend and engineering bandwidth whenever legacy pipeline cutovers slip. *Mitigation:* Price explicit dual-run duration scenarios (`[TBD — base vs. delayed months]`) into Gate-1 TCO and enforce incremental domain-by-domain decommissioning milestones.
5. **Accounting Reclassification Shock (All Options):** Late Finance determination moving expected CAPEX development costs into OPEX (or vice versa for cloud/SaaS implementation fees) can breach annual operating-budget envelopes even when cash TCO is unchanged. *Mitigation:* Secure formal Controllership sign-off at Gate 1 prior to final option selection.

### 3.3 Governance Triggers for Recommendation Revision

During Gate-1 verification and subsequent execution, any modification to the architectural posture must explicitly classify its revision trigger to preserve audit traceability:
* **Trigger A — Enterprise Condition Shift:** Material change in business context (e.g., M&A integration, new data-residency regulation, AI workload surge altering compute profiles).
* **Trigger B — Newly Discovered Baseline Fact:** Gate-1 ABC audit, technical spike, or RFP BAFO reveals empirical data contradicting prior assumptions (e.g., unusable legacy assets, locked cloud commitments, non-negotiable vendor renewal terms).
* **Trigger C — Executive Mandate Change:** CTO or Procurement VP revises decision thresholds (e.g., stricter time-to-value deadline, reduced CAPEX/OPEX envelope, revised lock-in tolerance).

---

## 4. Missing-Input Verification Checklist & Conditional Forks (`open_fork`)

Because enterprise-specific quantitative figures are absent from the initial brief, decision uncertainty is resolved through **five high-leverage Conditional Forks (`open_fork`)**—each tied directly to a hypothesis split and explicit decision-flip trigger—rather than unfocused data collection.

### 4.1 High-Leverage Conditional Forks (`open_fork`)

| Fork ID | Unverified Decision Input (`[TBD / Verification Needed]`) | Competing Hypothesis Split | Explicit Decision-Flip Thresholds | Minimal Verification Artifact & Owner |
|---|---|---|---|---|
| **OF-01: Legacy Defect vs. Structural Ceiling** | Share of current Data Ops hours and incidents caused by fixable pipeline/query hygiene vs. structural platform scalability/compliance limits (`[TBD % / hours]`). | Status Quo ABM Fix vs. Replatforming (H1/H2) | **Branch A:** Fixable operational defects account for majority of pain and existing core meets 3-year scale/compliance needs → **Pivot to Incremental Remediation + Selective Reuse** (prune full replatforming).<br>**Branch B:** Structural scalability, concurrency, or compliance ceilings bind current stack → **Proceed with Replatforming Evaluation (OF-02 to OF-05).** | 12-month incident/ticket log ABC breakdown & architecture capacity assessment.<br>**Owner:** Data Ops Lead & Enterprise Architect (`[TBD — Gate 1]`). |
| **OF-02: Workload Growth & Consumption Elasticity** | Projected 3–5 year data volume, query concurrency, streaming/AI workload growth, and vendor marginal pricing curve (`[TBD TB / compute units / % CAGR]`). | H1 (Buy) vs. H2 (Hybrid/Build) | **Branch A:** Low-to-moderate, predictable workload growth where Turnkey Buy 3–5 yr relevant TCO stays within `[TBD %]` of Hybrid Reuse → **Favor Turnkey Full Buy** for simplicity and speed.<br>**Branch B:** High or volatile compute growth where consumption-pricing elasticity pushes Turnkey Buy TCO above Hybrid Reuse by > `[TBD %]` → **Favor Governed Hybrid Reuse** (or Selective Build if extreme). | 3–5 yr workload forecast from business/data teams + normalized vendor consumption-tier pricing scenarios (Low / Base / Peak).<br>**Owner:** CTO Architecture & Procurement (`[TBD — Gate 1]`). |
| **OF-03: Specialized Engineering Capacity & Opportunity Cost** | Available senior data-platform/SRE headcount, realistic hiring lead time, fully loaded annual cost, and displaced product-roadmap ROI (`[TBD FTEs / months / $]`). | H1 (Buy) vs. H2 (Build/Hybrid) vs. H3 (Glue Failure) | **Branch A:** Dedicated platform-engineering hiring exceeds target time-to-value window (`[TBD months]`) or displaces higher-priority core product work → **Disqualify Full Build**; constrain Hybrid Reuse to managed primitives or pivot to **Full Buy**.<br>**Branch B:** Verified platform team capacity exists for open-core integration without starving product roadmaps → **Hybrid Reuse (and Selective Build if OF-02/04 warrant) remains viable.** | HR/Engineering staffing plan, open-req lead-time history, and CTO roadmap opportunity-cost assessment.<br>**Owner:** CTO & Engineering Finance (`[TBD — Gate 1]`). |
| **OF-04: Negotiated Renewal Caps, Committed Spend & Exit Cost** | Actual RFP BAFO pricing, multi-year renewal uplift cap, usable existing cloud commit balances, data-egress rates, and contractual termination-assistance terms (`[TBD $ / % cap]`). | H1 (Buy) vs. H2 (Hybrid) | **Branch A:** Vendors grant enforceable multi-year renewal cap (`≤ [TBD %]`), credit existing cloud commits, and provide low-friction data-egress/exit terms → **Significantly strengthens Full Buy / Managed Hybrid.**<br>**Branch B:** Uncapped renewal escalation, proprietary lock-in, or non-creditable cloud commitments create severe Year 3–5 cliff → **Mandates Open-Format Hybrid Reuse or Selective Build.** | Standardized RFP BAFO comparison sheet, existing cloud EDP/enterprise contract terms, and redlined Master Services Agreement (MSA) exit clauses.<br>**Owner:** Procurement VP & Legal (`[TBD — Gate 1]`). |
| **OF-05: Open-Interface Decoupling Feasibility (Integration Tax Test)** | Actual engineering effort and operational latency required to run open table formats and connect reusable legacy modules with managed commercial services (`[TBD engineering weeks / SLA impact]`). | H2 (Governed Hybrid) vs. H3 (Integration-Tax Failure) | **Branch A:** Spike confirms clean open-format interoperability with bounded glue maintenance (`≤ [TBD %]` of team capacity) and intact SLA traceability → **Locks Governed Hybrid Reuse.**<br>**Branch B:** High glue-code complexity, broken lineage/security parity, or multi-vendor troubleshooting friction → **Rejects Hybrid Reuse**; forces binary choice between **Turnkey Full Buy** (if OF-04 holds) or **Cohesive Build** (if OF-03 holds). | 4–6 week technical decoupling spike report with measured integration effort, latency, and security/lineage parity verification.<br>**Owner:** CTO Principal Architect (`[TBD — Gate 1]`). |

*Note on Deferred Details (Explicitly Excluded from Gate-1 Inquiry):* Granular BI visualization tool selection, secondary long-tail connector brand preferences, cosmetic catalog UI features, and non-binding vendor roadmap promises do **not** flip the core Build vs. Buy vs. Hybrid architectural decision and are deferred until after Gate-1 posture selection.

### 4.2 Consolidated Missing-Input Verification Checklist

| Verification Category | Exact Input Needed (`[TBD / Verification Needed]`) | Required Source Artifact | Accountable Owner | Target Gate |
|---|---|---|---|---|
| **Scope & Commitments** | Exact in-scope platform layers; remaining committed multi-year cloud/vendor spend and termination penalties | Cloud EDP / enterprise contract schedule; architecture scope charter | Procurement VP & CTO | `[TBD — Week 2]` |
| **ABC Operational Baseline** | Historical 12-month Data Ops incident volume, connector breakage hours, schema-change frequency, on-call staffing cost | Ticketing system logs, payroll/burdened rate bands (not sunk historical capex) | Data Ops Lead & Eng Finance | `[TBD — Week 3]` |
| **Workload & Elasticity** | 3–5 year projected data storage, ingestion volume, query concurrency, and streaming/AI demand curves (Low / Base / Peak) | Business & analytics demand forecast | CTO / Data Platform Lead | `[TBD — Week 3]` |
| **Commercial & Exit Terms** | Apples-to-apples RFP BAFO quotes, consumption-unit rate cards, renewal uplift caps, egress fees, termination-assistance SLAs | Standardized RFP response matrix & draft MSA redlines | Procurement VP & Legal | `[TBD — Week 5]` |
| **Technical Feasibility** | Empirical glue-engineering effort, open-table interoperability, and legacy-module reuse viability | Time-boxed decoupling technical spike report | CTO Principal Architect | `[TBD — Week 5]` |
| **Accounting Boundary** | Formal OPEX vs. CAPEX, internal-use software capitalization, and SaaS implementation-cost accounting classification | Written Controllership accounting policy memo | Corporate Finance / Controllership | `[TBD — Week 3]` |

---

## 5. Slide-by-Slide Page Blueprint (6 Main Slides + Backup Partition)

### 5.1 Deck-Level Visual, Copy & Governance Standards

* **Slide Architecture & Separation:** Strictly **6 high-density Main slides** advancing the executive comparison and decision chain. Detailed cost-input worksheets, raw vendor RFP scorecards, accounting policy checklists, and legacy inventories are partitioned behind a **Backup Divider** so the main deck retains executive argument density.
* **Color Restraint:** Structural palette locked to monochrome black/charcoal/gray/white (`#000000`, `#333F48`, `#505050`, `#F2F2F2`, `#FFFFFF`) across 85–90% of visual elements. Semantic Accent Blue (`#0077C8` — recommendation / focal boundary) and Alert Red (risk / non-decision consequence) are restricted to 10–15% of ink on **at most 1–2 decisive nodes per diagram**. Body copy never uses accent blue.
* **Visual Routing, Diversity & Non-Fabrication Rule:** Every slide uses a **distinct primary visual archetype** (zero adjacent visual repetition; maximum single-archetype share = 16.7%, well under the 35% cap). Because comparable quantitative cost figures are currently `[TBD / Verification Needed]`, **no fabricated quantitative charts are drawn in this pre-baseline version**; structural diagrams carry the comparative logic now, with an explicit upgrade path to quantitative stacked/sensitivity charts once Gate-1 data land.
* **Orthogonality, Spacing & Legibility Floor:** All comparison matrices and swimlanes enforce strict 2D orthogonality (pure single-dimension rows/columns, zero compound pipe-joined rows, zero header-echoing first rows). Status badges/pills maintain `≥8px` vertical clearance above body text and `≥12px` horizontal clearance from adjacent titles. Body text uses `14pt` standard (`≥9pt` absolute floor for annotations/footnotes), zero clipping, and zero duplicate facts per page. Visible slide headers, navigation labels, and body text contain **zero component IDs, zero chart-type names, zero first/second-person pronouns, and concise visible copy (≤120 words / ≤200-character-equivalent executive density per slide)**.

---

### 5.2 Main Deck Page-by-Page Blueprint (Slides 1–6)

#### Slide 1 — Executive Posture & Architectural Ownership Boundary
* **Assertion Headline:** Governed Hybrid Reuse Is the Provisional Optimal Posture Pending Verified Scale, Talent, and Lock-In Gates
* **Subtitle:** Enterprise Data Platform Architectural Scope | Pre-Baseline Conditional Assessment (3–5 Year Evaluation Horizon [TBD])
* **Single Core Claim:** Separating commodity data execution (buy/managed) from open-standard storage and domain governance (own/reuse) balances CTO sovereignty with Procurement commercial discipline, subject to Gate-1 validation.
* **Primary Visual Recommendation:** **Layered Architecture Frame** (`architecture_frame`, 5 horizontal platform strata from bottom infrastructure to top governance/serving; single centered primary visual occupying ~70% body area cleanly below header rule with bottom-anchored source footer).
  * *Focus & Color Discipline:* 4 strata rendered in neutral monochrome gray/white; only **2 decisive elements** carry semantic accent—**Accent Blue** on the *Open Table & Metadata Decoupling Seam* (core recommended control boundary) and **Alert Red** on the *Proprietary Query/Workflow Lock-In Risk Interface*.
  * *Qualitative Layering Note:* If an alternative concentric-layer executive view (`exploded-layers`, 3–4 qualitative strata × 3–4 equal-angle sectors) is ever requested for architectural ownership briefings, it must remain strictly qualitative with equal sector angles and must never encode numerical TCO shares.
* **Visible-Copy Outline (Concise Slide Text — No Component IDs):**
  * **Core Judgment Strip (Top Callout):** Hybrid Reuse provisionally outperforms pure Build (talent/time drag) and Turnkey Buy (renewal/consumption lock-in); final lock requires Gate-1 empirical proof.
  * **5 Platform Strata Ownership Map:**
    1. *Domain Governance, Security & Semantic Layer* — **Build / Own Internally** (Enterprise differentiation & compliance liability)
    2. *Orchestration & Metadata Lineage* — **Open-Standard Core / Selective Reuse** (Portable control plane)
    3. *Storage & Table Format Layer* — **Open Table Standard [Focal Control Seam]** (Decouples data from proprietary engines)
    4. *Compute, Transformation & Connectors* — **Buy Managed Commodity Services** (Avoids undifferentiated infra engineering)
    5. *Base Cloud IaaS & Legacy Assets* — **Reuse Existing Cloud Commitments & Viable Modules** (Respects committed-spend baseline)
  * **Boundary Callout:** All dollar figures, workload volumes, and accounting treatments remain `[TBD]` pending Gate-1 audit and RFP BAFO.
* **Source & Boundary Footnote:** Scope boundary subject to CTO confirmation; provisional judgment conditional on Open Forks OF-01 through OF-05.

---

#### Slide 2 — Parallel Architectural & Commercial Tradeoff Comparison
* **Assertion Headline:** Each Sourcing Posture Shifts Cost and Risk Between Engineering Capacity and Commercial Exposure
* **Subtitle:** Orthogonal Comparison Across Four Viable Options | CTO Architectural Criteria & Procurement Commercial Criteria (Qualitative Pre-Quote)
* **Single Core Claim:** No option dominates every criterion; Build trades vendor fees for permanent headcount rigidity, Buy trades build effort for consumption and renewal risk, and Hybrid Reuse hinges on integration governance.
* **Primary Visual Recommendation:** **Parallel Multi-Dimensional Comparison Matrix** (`dimension_compare`, 4 parallel option columns × 5 pure orthogonal evaluation rows).
  * *Strict 2D Orthogonality & Spacing Check:* Columns represent the 4 mutually exclusive options (*Status Quo / Fix*, *Full Build*, *Turnkey Full Buy*, *Governed Hybrid Reuse*), with every column header badge encoding the **single uniform attribute** of *Sourcing Posture*. Every row encodes **one pure, indivisible dimension** (zero compound rows such as "Control & Exit", zero pipe-separated fields, zero row repeating column headers). Pill-to-text vertical gap `≥8px`; title-to-pill gap `≥12px`.
  * *Focus & Color Discipline:* Neutral monochrome cells across 85% of matrix; **Accent Blue** highlights the *Governed Hybrid Reuse* column header and its *Open-Standard Exit Optionality* cell; **Alert Red** marks *Turnkey Buy — Exit / Renewal Exposure* and *Full Build — Talent Opportunity Cost*.
* **Visible-Copy Outline (Concise Slide Text — No Component IDs):**
  * **Columns:** Status Quo (Baseline) | Full Build (Custom/OSS) | Turnkey Full Buy (Managed) | Governed Hybrid Reuse (Provisional)
  * **Row 1 — Delivery Velocity:** Immediate; incremental fixes | Slowest (`[TBD]` hiring & assembly) | Fastest initial go-live | Phased; reuses viable base
  * **Row 2 — Engineering Opportunity Cost:** High reactive firefighting | Highest; permanent specialized SRE | Lowest infra build; needs FinOps | Moderate; focused on core seams
  * **Row 3 — Architectural Extensibility:** Constrained by legacy debt | Full control across all layers | Bound to vendor roadmap | High on data/governance layers
  * **Row 4 — Commercial Predictability:** Known legacy base; rising fixes | Fixed payroll; volatile IaaS | Variable usage risk; renewal cliff | Bounded via open-core competition
  * **Row 5 — Exit & Switching Exposure:** Deferred replacement risk | Low vendor lock-in | High refactoring & egress cost | Low **if** open formats enforced
* **Source & Boundary Footnote:** Non-commensurable CTO and Procurement dimensions preserved without artificial weighted scoring; quantitative metrics `[TBD]` at Gate 1.

---

#### Slide 3 — Full-Lifecycle TCO Boundaries & Cross-Functional Burden Shifting
* **Assertion Headline:** Year-One Quotes Distort True TCO Once Sunk Spend Exclusions, Operational Drivers, and Exit Costs Enter
* **Subtitle:** Six-Stage Lifecycle Cost Ownership & Activity-Based Cost Drivers | Relevant-Cost Boundary (Quantitative Model Deferred Pending Gate-1 Inputs)
* **Single Core Claim:** Decision-relevant TCO depends on where ongoing operational activities, dual-run overlap, and exit penalties land across CTO, Data Ops, Procurement, and Finance—not solely on initial acquisition price.
* **Primary Visual Recommendation:** **Cross-Functional Lifecycle Swimlane** (`swimlane_flow`, 6 sequential lifecycle stage columns × 4 pure organizational owner rows + dedicated bottom cost-driver carrier strip).
  * *Strict Swimlane Orthogonality Check:* Columns = 6 TCO lifecycle phases (*1. Acquisition*, *2. Transition / Dual-Run*, *3. Ongoing Ops & Usage*, *4. Change & Compliance*, *5. Governance & FinOps*, *6. Exit & Decommission*). Rows = strictly pure organizational owners (*CTO / Architecture*, *Data Ops / SRE*, *Procurement / Legal*, *Finance / Controllership*). Shared ABC cost drivers and Relevant-Cost filters reside exclusively in the dedicated bottom carrier strip (never mixed into org rows).
  * *Quantitative Non-Fabrication & Upgrade Note:* No quantitative bar or waterfall chart is fabricated while baseline dollars are `[TBD]`. Upon Gate-1 completion, this structural view is paired with or upgraded to a quantitative **Stacked Lifecycle TCO & Sensitivity Chart** (`ft_chart`) showing verified Low / Base / Peak scenarios.
  * *Focus & Color Discipline:* Monochrome swimlanes; **Alert Red** marks the 2 routinely omitted cost traps (*Stage 2 Dual-Run Overlap* and *Stage 6 Exit / Renewal Cliff*); **Accent Blue** highlights the *Relevant-Cost Filter* on the bottom strip.
* **Visible-Copy Outline (Concise Slide Text — No Component IDs):**
  * **Org Swimlanes across 6 Stages:**
    * *CTO / Architecture:* Design & integration setup → Refactoring & spike → Core platform evolution → Security/CVE upgrades → Interface enforcement → Format portability & cutover
    * *Data Ops / SRE:* Environment readiness → Parallel legacy + target run **[Omitted Trap]** → Ticket/connector/on-call load → Patching & audit evidence → Capacity tuning → Legacy decommission
    * *Procurement / Legal:* RFP & MSA negotiation → Vendor PS oversight → Consumption tier monitoring → Contract change orders → SLA & renewal governance → Egress & exit terms **[Omitted Trap]**
    * *Finance / Controllership:* CAPEX/OPEX ruling `[TBD]` → Dual-run budget control → Flexible usage variance → Compliance cost tracking → Chargeback & rolling forecast → Asset write-down / contract close
  * **Bottom Cost-Driver & Relevant-Cost Strip:** *Include:* Incremental cash, avoidable legacy ops, engineering opportunity cost, ABC drivers (connectors, schema churn, compute units, incident hours). *Exclude:* Sunk legacy spend & non-reducible committed contracts (retain ticket logs strictly as volume baseline).
* **Source & Boundary Footnote:** Accounting treatment (OPEX vs. CAPEX) requires formal Controllership determination; dollar cells remain `[TBD]` until Gate-1 audit and RFP BAFO.

---

#### Slide 4 — Executive Dissent, Failure Modes & Governed Target Boundary
* **Assertion Headline:** Hybrid Reuse Fails Without Decoupling Discipline, Just as Buy Fails Under Uncapped Consumption
* **Subtitle:** As-Is Failure Traps vs. To-Be Governed Architectural & Commercial Guardrails | Explicit Separation of Assumptions from Facts
* **Single Core Claim:** Selecting a posture without enforcing its binding architectural and contractual prerequisites recreates legacy cost traps under a new label.
* **Primary Visual Recommendation:** **As-Is vs. To-Be Contrast Diagram** (`as_is_to_be`, structured left-to-right shift displaying As-Is / Unmanaged Failure Modes → Explicit Intervention Guardrails [Center Bridge] → To-Be Governed Target State, with asymmetric 65% focal contrast + 35% muted context sidebar summarizing steel-manned dissent boundaries).
  * *Focus & Color Discipline:* Monochrome baseline and context cards; **Alert Red** marks the single highest-severity anti-Hybrid risk (*Unmanaged Glue-Code & Split-Blame Failure*); **Accent Blue** marks the *3 Binding Decoupling & Contractual Guardrails* in the center bridge.
* **Visible-Copy Outline (Concise Slide Text — No Component IDs):**
  * **Left (Unmanaged Failure Traps across Options):**
    * *Unmanaged Hybrid:* Multi-vendor licensing + heavy custom glue code + split outage blame (**Worst-of-Both-Worlds Tax**).
    * *Uncapped Buy:* Unoptimized queries trigger runaway variable bills + steep Year-3 renewal cliff.
    * *Under-Staffed Build:* SRE attrition converts custom open-source tools into unmaintainable legacy debt.
    * *Unremediated Status Quo:* Recurring pipeline firefighting consumes engineering budget without scaling.
  * **Center Bridge (Binding Intervention Assumptions — Required for To-Be):**
    1. *Open Storage / Metadata Seam:* Zero proprietary data-format lock-in.
    2. *Single Integration Owner & Vendor Cap:* Clear CTO accountability; bounded component count (`[TBD]`).
    3. *FinOps & Contractual Caps:* Auto-suspend query limits + MSA renewal ceiling (`[TBD %]`) + exit assistance.
  * **Right (To-Be Governed State — Conditional Projection):**
    * Modular engine swaps without full data migration.
    * Predictable unit economics under flexible budgeting.
    * Engineering capacity concentrated on differentiating domain & governance layers.
  * **Compact Dissent Boundary Note (Right/Bottom Context):** If the technical spike cannot hold integration glue below `[TBD %]` of team capacity, Hybrid Reuse is disqualified in favor of capped Full Buy.
* **Source & Boundary Footnote:** Intervention prerequisites are explicit assumptions, not established facts; feasibility tested during Gate-1 technical spike (OF-05).

---

#### Slide 5 — Decision-Flip Thresholds & Conditional Fork Routing
* **Assertion Headline:** Five Verifiable Thresholds Determine Whether to Lock Hybrid Reuse or Pivot to Buy, Build, or Fix
* **Subtitle:** Mutually Exclusive IF–THEN Decision Routing | Open-Fork Governance for Unprovided Quantitative Inputs
* **Single Core Claim:** Rather than guessing missing numbers, Gate-1 evidence routes the final sourcing commitment deterministically across four mutually exclusive threshold branches.
* **Primary Visual Recommendation:** **Conditional Triage Flow** (`triage_flow`, 4 mutually exclusive horizontal routing tracks: *IF Triggering Empirical Condition* → *THEN Target Posture & Operational Boundary* → *Merged Joint Approval Gate* on the right).
  * *Archetype Integrity Check:* Conditional IF–THEN threshold rules are explicitly placed in a Triage Flow—never forced into a parallel dimension-comparison matrix.
  * *Focus & Color Discipline:* 3 alternative pivot tracks in neutral gray; **Accent Blue** highlights Track 3 (*Provisional Default: Governed Hybrid Reuse Track*); **Alert Red** flags the disqualification trigger inside Track 2 (*Hybrid Glue-Tax Failure / Talent Shortage Pivot*).
* **Visible-Copy Outline (Concise Slide Text — No Component IDs):**
  * **Track 1 — Legacy Fix Sufficient (OF-01):** *IF* ABC audit shows majority of ops pain stems from fixable pipeline defects and existing stack meets 3-yr scale/compliance → *THEN* **Incremental Remediation + Selective Reuse** (defer replatforming spend).
  * **Track 2 — Talent Scarce / Moderate Scale / Capped RFP (OF-02, OF-03, OF-04, OF-05):** *IF* platform hiring exceeds `[TBD]` delivery window OR decoupling spike shows high glue tax, AND RFP secures renewal cap (`≤ [TBD %]`) + exit rights → *THEN* **Turnkey Full Buy** with strict FinOps spend caps.
  * **Track 3 — High Scale Elasticity + Verified Decoupling [Provisional Default] (OF-02, OF-04, OF-05):** *IF* compute growth makes turnkey consumption TCO exceed Hybrid by `> [TBD %]` OR renewal terms remain uncapped, AND spike confirms clean open-core interoperability → *THEN* **Governed Hybrid Reuse** (buy managed primitives, own open storage/governance).
  * **Track 4 — Extreme Scale / Strict Sovereignty + Verified SRE Bench (OF-02, OF-03):** *IF* regulatory/sovereignty rules bar managed vendors AND dedicated platform SRE capacity is secured without displacing core product ROI → *THEN* **Selective Core Build**.
  * **Right Merged收口 / Gate:** Joint CTO & Procurement VP Gate-1 Binding Selection (with Finance OPEX/CAPEX sign-off).
* **Source & Boundary Footnote:** Exact numerical cutoff values (`[TBD %]`, `[TBD months]`) calibrated jointly by CTO, Procurement VP, and Finance at Gate 0 before RFP BAFO scoring.

---

#### Slide 6 — Tiered Executive Decisions & Six-Week Verification Plan
* **Assertion Headline:** Approve Gated Hybrid Baseline Now and Complete Five Verification Checks Before Multi-Year Commitment
* **Subtitle:** Tiered Executive Authorization & Sequenced Verification Roadmap | Four-Element Decision Governance
* **Single Core Claim:** A disciplined 6-week parallel verification sprint resolves every decision-flipping unknown before committing multi-year vendor spend or permanent platform headcount.
* **Primary Visual Recommendation:** **Tiered Decision Ask Layout** (`decision_ask`, default tiered focus hierarchy—strictly avoiding flat egalitarian decision tables).
  * *Tiered Focus Structure:*
    1. **Top P0 Primary Decision Focus Card** (full-width high-contrast white/charcoal card with **Accent Blue** primary authorization header + **Alert Red** bordered *Impact of Non-Decision* callout box).
    2. **Middle P1 Supporting Verification Cards** (light-gray secondary container holding the two mandatory Finance/Data Ops prerequisite mandates).
    3. **Bottom Lightweight Coordination & Gate Strip** (compact milestone bar mapping Weeks 1–6 handoffs to Final Sourcing Gate).
* **Visible-Copy Outline (Concise Slide Text — No Component IDs):**
  * **P0 — Primary Joint Decision Required (`[TBD — Target: T+1 Week]`):**
    * *Action:* Adopt **Governed Hybrid Reuse** as provisional RFP/spike baseline; freeze multi-year vendor signatures and permanent platform-engineering requisitions until Gate 1.
    * *Impact of Delay (Red Callout):* Risks locking unverified multi-year consumption exposure or initiating sunk custom engineering without comparable baseline economics.
    * *Owners:* CTO & Procurement VP.
  * **P1 — Supporting Mandates (`[TBD — Target: T+3 Weeks]`):**
    * *ABC Operational Baseline Audit:* Quantify ticket/connector/compute cost drivers and committed cloud balances; strip out sunk costs. *(Owner: Data Ops Lead & Eng Finance; Delay Risk: Non-comparable TCO).*
    * *Accounting Policy Ruling:* Issue formal OPEX vs. CAPEX & capitalization classification across Build, Buy, and Hybrid contracts. *(Owner: Corporate Finance / Controllership; Delay Risk: Late budget reclassification).*
  * **Bottom Coordination Strip (Sequenced Path to Binding Lock):**
    * *Weeks 1–3:* Scope charter, committed-spend ledger & ABC baseline *(CTO / Data Ops / Procurement)*
    * *Weeks 2–5:* Normalized multi-scenario RFP + MSA renewal/exit redlines *(Procurement / Legal)*
    * *Weeks 3–5:* Open-format decoupling & legacy-reuse technical spike *(CTO Principal Architect)*
    * *Week 6 (Gate 1):* Reconcile BAFO + ABC TCO + Spike against OF-01–05 → Binding Sourcing Decision *(CTO, Procurement VP, Finance)*
* **Source & Boundary Footnote:** Relative week cadence is proposed and requires calendar confirmation at Gate 0; zero external contractual commitments authorized prior to Week 6 Gate 1.

---

### 5.3 Backup / Appendix Partition (Excluded from Main Deck Flow)

The following reference materials are positioned behind a dedicated **Backup Divider** for Q&A verification and audit traceability, keeping the 6-slide Main deck crisp and decision-focused:

* **Backup B-1 — Committed Spend & Sunk Cost Reconciliation Schedule (`[TBD]`):** Line-item separation of existing cloud enterprise agreements, legacy license expiration dates, and excluded sunk historical investments.
* **Backup B-2 — Activity-Based Costing (ABC) Operational Driver Worksheet (`[TBD]`):** Granular activity-to-driver mapping (connector maintenance, schema churn, incident response, compliance audits, on-call coverage) ready for Gate-1 population.
* **Backup B-3 — Standardized RFP Commercial & Contractual Exit Checklist:** Required vendor response template covering Low/Base/Peak consumption curves, renewal uplift ceilings, data-egress fee schedules, and termination-assistance SLAs.
* **Backup B-4 — Accounting Policy Verification Memo Template:** Structured questions for Corporate Controllership covering internal-use software capitalization, cloud-hosting implementation fees, and multi-element contract allocation.
* **Backup B-5 — Technical Decoupling Spike Test Plan:** Pass/fail evaluation criteria for open table format interoperability, lineage/IAM parity, and legacy asset reuse boundaries.

---

## 6. Pre-Delivery Quality Verification Checklist

Before rendering final slides or distributing the executive package, verify all five objective governance gates:

1. **Assertion-Driven Structure:** Every slide headline states one complete, defensible executive judgment; body content supplies strictly the supporting evidence, tradeoff logic, or boundary condition without burying unexpanded assumptions in titles.
2. **Prose & Voice Discipline:** Zero first-person pronouns, zero direct audience address, zero colloquialisms or empty buzzwords, zero speaker-coaching meta-narration, and zero fabricated numerical figures (`[TBD / Verification Needed]` preserved cleanly wherever enterprise inputs are absent).
3. **Visual Fidelity & Focus Balance:** All 6 Main slides employ distinct structural visual archetypes (no adjacent repeats; no fabricated quantitative charts prior to verified data); 85–90% of each visual remains neutral monochrome with semantic blue/red limited to 1–2 decisive nodes; matrices and swimlanes maintain strict 2D orthogonality and `≥8px` / `≥12px` spacing clearances.
4. **Copy Budget & Main/Backup Hygiene:** Every Main slide stays within executive visible-copy density limits with zero duplicated facts, readable typography (`14pt` body / `≥9pt` floor), zero component IDs in visible text, and all detailed worksheets offloaded to Backup.
5. **Actionable Decision Closure:** Final slide explicitly closes with tiered authorizations (P0/P1/Coordination), specifying exact decision/action, consequence of non-decision, accountable owner, and target gate for every item.
