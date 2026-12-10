# Executive Report Plan: Enterprise Data Platform Build vs. Buy vs. Hybrid Reuse Tradeoff Comparison

**Target Audience:** Chief Technology Officer (CTO) & Vice President of Procurement  
**Communication Objective:** Decision-grade architectural and Total Cost of Ownership (TCO) comparison across Full Build, Commercial Buy, and Hybrid Reuse  
**Decision Readiness Status:** Pre-Commitment Analytical Framework — Conditional Working Recommendation Only (binding vendor award and multi-year staffing commitments remain gated pending verification of `[TBD / Verification Needed]` enterprise baselines)  
**Evaluation Scope:** Enterprise data platform lifecycle spanning ingestion, storage/compute, governance/security, and domain analytics/ML over a uniform planning horizon (`[TBD / Verification Needed: 3-year vs. 5-year lifecycle window]`)

---

## 1. Executive Conclusion & Decision Ask / Next-Step Arrangement

### 1.1 Executive Conclusion (Working Thesis)
- **Core Claim:** **Hybrid Reuse**—procuring commodity infrastructure layers (managed compute/storage engines, standard ingestion connectors, baseline observability) under open-format portability terms while retaining or building proprietary domain pipelines, semantic layers, and governance logic internally—represents the strongest working architectural and commercial default. Neither Full Build nor turnkey Commercial Buy simultaneously resolves engineering opportunity cost and long-term commercial lock-in.
- **Economic & Architectural Basis:** Relevant cash-flow divergence across delivery models is driven primarily by three post-deployment mechanisms rather than Day-1 license quotes or initial build labor: (1) steady-state variable consumption elasticity under commercial usage pricing, (2) ongoing opportunity cost of scarce platform engineers maintaining undifferentiated infrastructure, and (3) contract renewal leverage and exit/egress friction at Year 3–5.
- **Explicit Tradeoff & Boundary Concession:** Hybrid Reuse is **not** unconditionally optimal. It introduces a distinct **integration-glue and multi-vendor governance tax** that can degrade into the "worst of both worlds" if interface boundaries remain unstandardized or if fragile legacy assets are reused out of sunk-cost bias. Where proprietary differentiation is low and vendor contracts cap consumption and egress risk, **Commercial Buy** dominates; where sustained workload scale and sovereign/IP mandates make usage-based pricing structurally uneconomic, **Full Build** dominates.
- **Conditionality Boundary:** Because enterprise-specific workload baselines, internal fully loaded engineering rates, active contract commitments, and formal vendor proposals are currently unprovided (`[TBD / Verification Needed]`), this comparison establishes the decision architecture, parametric flip thresholds, and mandatory pre-commitment verification gate rather than a binding selection.

### 1.2 Tiered Decision Ask

| Priority Tier | Matter & Recommended Option | Consequence of Inaction / Premature Commitment | Accountable Owner | Target Deadline |
| :--- | :--- | :--- | :--- | :--- |
| **P0 — Primary Decision (Gate Authorization)** | Authorize a structured **Joint Architecture & Commercial Verification Gate** to close the five decision-flipping `open_fork` baselines (audited workload telemetry, Activity-Based Costing [ABC] ops audit, legacy asset viability check, structured vendor RFI with exit-clause redlines) prior to any platform award or headcount commitment. | Proceeding without verified baselines risks two irreversible errors: committing to Full Build locks multi-year fixed payroll and delays business delivery; committing to Commercial Buy locks unpriced consumption growth and high exit/switching penalties. | CTO & VP of Procurement (Joint Sign-Off) | `[TBD / Verification Needed: Gate Authorization Date]` |
| **P1 — Companion Authorization A** | Charter Corporate Finance to issue a formal accounting determination on CAPEX vs. OPEX classification, internal software capitalization eligibility, and cloud hosting arrangement treatment across all three options. | Misclassifying build labor or multi-year SaaS commitments distorts EBITDA, cash-flow budgeting, and capital-allocation approvals at final board review. | Corporate Finance / Controller (Sponsored by Procurement VP) | `[TBD / Verification Needed: Prior to Final TCO Sign-Off]` |
| **P1 — Companion Authorization B** | Institute a temporary renewal freeze on discretionary, overlapping data tooling contracts exceeding `[TBD / Verification Needed: materiality threshold]` during the verification gate. | Uncoordinated departmental renewals expand committed costs and create stranded dual-run overlap regardless of the final platform model selected. | VP of Procurement | Effective upon P0 approval |
| **Coordination Strip (Supporting Execution)** | Align Data Engineering (ABC workload and legacy-health audit), InfoSec/Legal (regulatory residency and contractual exit/egress redlines), and Business Domain Leads (differentiation and SLA confirmation) on a single shared scope baseline. | Fragmented inputs produce non-comparable vendor bids and unverified internal build estimates, invalidating the TCO comparison. | Data Engineering Lead, Legal/InfoSec, Domain Owners | `[TBD / Verification Needed: Gate Close Date]` |

### 1.3 Next-Step Arrangement
1. **Lock Comparability Baseline (`[TBD / Verification Needed: Milestone 1]`):** CTO and Procurement VP freeze functional scope, SLA tiers (availability, latency, RTO/RPO), regulatory residency constraints, and the `[TBD / Verification Needed]` 3-to-5-year TCO horizon.
2. **Execute Five-Fork Fact Verification (`[TBD / Verification Needed: Milestone 2]`):** Engineering delivers audited ABC activity baselines and legacy module health diagnostics; Procurement collects standardized commercial RFI responses covering consumption rate cards, annual renewal caps, data egress pricing, and open-format exit obligations; Corporate Finance confirms accounting treatment.
3. **Populate Quantitative TCO & Sensitivity Model (`[TBD / Verification Needed: Milestone 3]`):** Translate verified inputs into comparable relevant-cost ranges and sensitivity scenarios (base, high-growth, and exit-stress cases) to test which conditional branch triggers.
4. **Final Selection & Award Gate (`[TBD / Verification Needed: Milestone 4]`):** Reconvene CTO, Procurement VP, and Finance to approve the surviving architectural model, lock contract guardrails, and release phased migration funding.

---

## 2. Analytical Framework, Principal Contradiction & Evidence Structure

### 2.1 Mandate Scale & Comparability Discipline
- **Mandate Scale Confirmation:** Before evaluating vendor features or granular engineering estimates, the decision scope must remain locked at the **enterprise platform architectural and commercial model level**—determining ownership boundaries across platform tiers and establishing TCO/exit governance—rather than premature tool-level feature scoring.
- **Strict Comparability Baseline (Anti-Strawman Rule):** All three options—Full Build, Commercial Buy, and Hybrid Reuse—must be normalized against identical:
  1. **Functional & Domain Scope:** Same covered data domains, workloads (batch, streaming, BI, ML), and user concurrency (`[TBD / Verification Needed]`).
  2. **Service-Level & Security Standards:** Equivalent availability, disaster recovery, encryption, auditability, and regulatory compliance guarantees (`[TBD / Verification Needed]`).
  3. **Evaluation Horizon & Growth Trajectory:** Identical lifecycle horizon (`[TBD / Verification Needed]`) and identical data volume / compute growth scenarios (`[TBD / Verification Needed]`).
  4. **Lifecycle Cost Boundary:** Comparable inclusion of internal labor, cloud infrastructure, third-party integration, security patching, governance oversight, and exit/portability obligations.
- **Rejection of Mechanical Composite Scoring:** Non-commensurable executive outcomes—cash outflow, scarce engineering capacity, architectural control, vendor concentration risk, and operational burden—are evaluated explicitly rather than collapsed into an arbitrary weighted sum. Each tradeoff specifies **which stakeholder absorbs the burden** (CTO operational/architectural exposure vs. Procurement commercial/cash-flow exposure).
- **Evidence Asymmetry Disclosure:** Commercial Buy proposals typically exhibit high Day-1 pricing clarity paired with low visibility into Year-3–5 consumption scaling, integration labor, and exit costs. Full Build estimates typically reflect optimistic initial development velocity while under-accounting for steady-state SRE toil, security maintenance, and talent attrition. Hybrid Reuse proposals often assume clean component modularity while under-pricing cross-boundary integration glue and multi-vendor SLA coordination. The verification gate explicitly audits each option's structural blind spot.

### 2.2 Principal Contradiction Working Hypothesis & Competing Strategic Paths
- **Working Hypothesis (Principal Contradiction):** The decisive architectural and economic tension is **not** a binary trade between internal engineering payroll and vendor license fees. It is the **structural mismatch between undifferentiated infrastructure toil—where commercial platforms capture strong multi-tenant economies of scale—and proprietary domain data assets, governance rules, and exit autonomy—where proprietary commercial lock-in creates compounding switching costs and variable-margin exposure**.
- **How the Principal Contradiction Governs Subordinate Problems:** Resolving the ownership boundary between commodity infrastructure and differentiating data layers directly determines downstream engineering staffing, FinOps exposure, migration duration, and renewal negotiating power. Treating all platform layers as a single all-build or all-buy monolith forces either excessive internal infrastructure maintenance or excessive vendor dependency.
- **Three Competing Strategic Paths:**
  - **Path H — Hybrid Reuse (Working Default):** Decouple the platform along open standards (open table/file formats, portable metadata/catalog contracts, containerized/portable orchestration). Procure managed/commercial services for commodity compute, storage, and standard connectors; reuse healthy internal modules and custom-build differentiating domain pipelines, semantic logic, and specialized governance/ML workflows.
  - **Path B — Commercial Buy (Competing Path):** Standardize end-to-end on an integrated commercial data platform to minimize internal platform engineering headcount and accelerate time-to-value, relying on contractual pricing caps and exit SLAs rather than architectural modularity to manage commercial risk.
  - **Path A — Full Build (Competing Path):** Construct and operate the platform internally on open-source and raw cloud infrastructure primitives to retain complete architectural control, eliminate vendor license margins, and meet bespoke performance, IP, or regulatory residency constraints that commercial platforms cannot economically satisfy.

### 2.3 Economic & Costing Architecture

#### A. Relevant Costing Filter (Cash-Flow & Decision Relevance)
Only costs and economic effects that **change as a direct consequence of selecting Build, Buy, or Hybrid Reuse** enter the decision calculus:
- **Included — Incremental Costs:** Net new cash outflows created by an option relative to the do-nothing/baseline path (new vendor subscriptions, usage/compute/egress fees, net new FTE hires or contractors, migration/dual-run infrastructure, external implementation integrators, security/audit tooling).
- **Included — Avoidable Costs:** Existing recurring cash outlays (retiring legacy warehouse licenses, third-party managed services, avoidable infrastructure) that demonstrably terminate under an option. Internal staff reallocation counts as cash savings **only** if budgeted headcount is eliminated or deferred; otherwise, it is measured strictly as Opportunity Cost.
- **Included — Opportunity Cost:** Economic value foregone when senior data/platform engineers are tied up building and patching commodity infrastructure instead of delivering revenue-impacting data products, AI capabilities, or regulatory programs (`[TBD / Verification Needed: prioritized backlog value]`).
- **Excluded — Sunk Costs:** Historical expenditure already incurred on legacy platforms, custom scripts, or prior discovery pilots. Existing internal components qualify for **Hybrid Reuse** solely if they lower *future incremental costs* relative to replacement—never to recover historical spend.
- **Constrained Timing Factor — Committed Costs:** Non-cancellable multi-year cloud commitments, active vendor licenses, or hosting contracts already locked prior to this decision (`[TBD / Verification Needed: expiry dates & penalty clauses]`). Committed costs do not favor keeping an inferior architecture long-term, but they govern **migration sequencing** and quantify mandatory **dual-run overlap cash exposure**.

#### B. Activity-Based Costing (ABC) & Activity-Based Management (ABM) Driver Map
Rather than applying flat overhead allocations or extrapolating historical lump-sum IT budgets, internal and hybrid resource consumption is decomposed across five operational activity pools:

| Activity Pool | Primary Cost Drivers (`[TBD / Verification Needed]`) | Whole-vs-Part ABM Insight |
| :--- | :--- | :--- |
| **1. Ingestion & Connector Operations** | Active source system count, schema drift rate, streaming vs. batch freshness SLAs | High-churn SaaS connectors favor commercial reuse; bespoke internal core-system feeds favor controlled internal adapters. |
| **2. Compute, Storage & Serving** | Raw/curated data volume (TB/PB), query concurrency, peak-to-average compute ratio, cross-region egress | Usage-based commercial pricing scales non-linearly under unmanaged query spikes; workload elasticity determines Build vs. Buy break-even. |
| **3. Platform Ops, SRE & Security** | Incident ticket volume, on-call coverage tier, CVE patching cadence, regulatory audit controls | **ABM Rule:** Historical incident hours caused by defective legacy scripts must not be extrapolated blindly; determine whether replacing the broken layer eliminates recurring toil. |
| **4. Domain Modeling, Governance & Catalog** | Business domain count, PII/lineage compliance rules, semantic model change frequency | Directly encodes enterprise domain logic; strong candidate for internal ownership regardless of underlying compute vendor. |
| **5. Integration Glue, FinOps & Vendor Oversight** | Number of decoupled vendors, cross-layer API/format bridges, renewal negotiation cycles, FinOps enforcement | **Critical Hidden Hybrid Driver:** Unbounded vendor proliferation shifts saved license fees into permanent cross-tool integration and governance labor. |

#### C. Full 6-Stage Lifecycle TCO Boundary
Each option is evaluated across six non-overlapping lifecycle stages (verifying applicability and eliminating double-counting across stages):
1. **Stage 1 — Acquisition, Architecture & Initial Build:** Software procurement/contracting, reference architecture design, initial engineering build or commercial setup.
2. **Stage 2 — Transition, Migration & Dual-Run:** Historical data backfill, pipeline refactoring, parallel run of legacy and target systems during committed-contract wind-down, staff training, and knowledge transfer.
3. **Stage 3 — Steady-State Run, Fixed Assurance & Variable Consumption:** Recurring vendor subscriptions, variable compute/storage/API usage, 24x7 SRE/support tiers, and baseline cloud infrastructure.
4. **Stage 4 — Change, Upgrade, Security & Compliance:** Major version upgrades, API deprecation rework, ongoing security hardening, regulatory audit evidence, and FinOps optimization.
5. **Stage 5 — Internal Governance, Integration & Oversight:** Vendor SLA enforcement, acceptance testing, cross-layer integration maintenance, and architectural standards governance.
6. **Stage 6 — Exit, Portability & Decommissioning:** Data extraction, cloud/vendor egress charges, rewriting proprietary SQL/orchestration dialects, contract termination liabilities, and legacy decommissioning.

#### D. Financial Accounting Boundary (Mandatory Finance Sign-Off)
CAPEX vs. OPEX split, internal software capitalization eligibility, cloud hosting implementation amortization, and depreciation schedules **cannot** be inferred from project labels ("build", "modernization", "subscription"). Formal classification depends on applicable accounting standards, contractual control over identifiable software assets, development stage, and enterprise accounting policy, and is explicitly routed to Corporate Finance under P1 Companion Authorization A.

### 2.4 Orthogonal Multi-Dimensional Comparison: Full Build vs. Commercial Buy vs. Hybrid Reuse
*(Each row represents a single pure evaluation dimension; no compound dimensions or fabricated scores.)*

| Pure Evaluation Dimension | Full Build (Open-Stack Internal) | Commercial Buy (Turnkey Managed Suite) | Hybrid Reuse (Modular Managed Core + Proprietary Layer) |
| :--- | :--- | :--- | :--- |
| **1. Cost Structure & Predictability** | High fixed upfront & recurring payroll + raw cloud infra; predictable base run-rate, high utilization risk if demand shifts. | Low upfront fixed cost; high exposure to variable consumption scaling and post-term renewal escalations. | Balanced fixed/variable split; managed infrastructure scales elastically while fixed engineering concentrates on core domain IP. |
| **2. Time-to-Value & Engineering Opportunity Cost** | Longest time-to-production; absorbs scarce senior platform/SRE capacity away from product & AI delivery. | Fastest Day-1 deployment; preserves engineering capacity for analytics, subject to vendor onboarding constraints. | Moderate ramp time; avoids rebuilding commodity engines while requiring upfront architecture & interface design discipline. |
| **3. Architectural Control & IP Differentiation** | Full control over engine internals, latency tuning, roadmap priority, and custom security/sovereignty patterns. | Dependent on vendor roadmap; proprietary abstractions constrain bespoke tuning and deep internal differentiation. | High control over domain data models, semantics, and governance; commodity engine roadmap delegated to vendor. |
| **4. Vendor Lock-In & Exit Portability** | Minimal software vendor lock-in (retains cloud infra portability considerations); highest internal key-person dependency. | Highest commercial and technical lock-in via proprietary storage formats, SQL dialects, and egress/migration friction. | Bounded vendor lock-in **if and only if** enforced via open table formats, decoupled storage, and contractual egress caps. |
| **5. Primary Failure Mode & Risk Bearer** | **Failure Mode:** Permanent infrastructure toil & talent attrition stall feature delivery. **Primary Bearer:** CTO. | **Failure Mode:** Uncontrolled usage sprawl & Year-3 renewal squeeze erode unit economics. **Primary Bearer:** Procurement VP & Finance. | **Failure Mode:** Integration glue tax & legacy defect carryover replicate both overhead and lock-in. **Primary Bearer:** Joint (CTO & Procurement VP). |

### 2.5 As-Is vs. To-Be Analytical Argumentation Ledger
- **Verified As-Is Baseline:** Current platform spend, active vendor contract terms, legacy workload telemetry, incident-hour breakdown, and available platform engineering capacity are currently unverified (`[TBD / Verification Needed]`). No baseline efficiency claim is asserted as fact.
- **Explicit Intervention Assumptions (Required for Hybrid Reuse To-Be Case):**
  1. Target workloads separate cleanly into commodity storage/compute/ingestion tiers versus proprietary domain/governance tiers.
  2. Open storage/table standards and decoupled compute interfaces are technically supported by shortlisted commercial engines without unacceptable latency penalties.
  3. Existing internal modules earmarked for reuse pass a technical-debt and defect-rate audit (reusable without disproportionate refactoring).
  4. Procurement secures enforceable contractual guardrails (consumption alerts/caps, renewal escalation ceilings, open-format exit support) prior to vendor award.
- **Conditional To-Be Outcome:** Under those four conditions, Hybrid Reuse converts undifferentiated infrastructure maintenance into bounded managed spend while preserving architectural portability and Year-3 commercial leverage. Failure of any single assumption triggers the corresponding conditional fork in Section 4.

---

## 3. Key Risks, Dissenting Views / Counter-Arguments & Boundary Conditions

### 3.1 Steelmanned Counter-Arguments, Rebuttals & Structural Guardrails

1. **Pro-Buy Objection — "Hybrid Reuse Becomes the Worst of Both Worlds (Integration Glue Tax)"**
   - *Counter-Argument:* Assembling best-of-breed commercial components alongside internal legacy modules creates fragile glue code, finger-pointing across vendor SLAs, fragmented security policies, and hidden FinOps overhead that erase license savings while sacrificing turnkey speed.
   - *Rebuttal & Concession:* This failure mode is real and frequent when hybrid architectures lack strict tier boundaries. Hybrid Reuse remains superior **only** under a **minimal-vendor modular discipline** (capping the number of decoupled infrastructure vendors and enforcing unified IAM, catalog, and open-table contracts). If verified integration-and-oversight labor exceeds net commercial and exit-risk savings, the comparison flips directly to Commercial Buy.

2. **Pro-Build Objection — "Commercial Consumption Pricing Erodes Unit Economics and Cedes Core Capability"**
   - *Counter-Argument:* Usage-based commercial data platforms appear inexpensive at pilot volume but compound rapidly under high-concurrency analytics and AI/ML pipelines, transferring long-term margin to the vendor while leaving internal teams unable to optimize deep engine bottlenecks.
   - *Rebuttal & Concession:* Valid at extreme, sustained, predictable compute intensity or where the data engine itself is a customer-facing competitive differentiator. However, for standard enterprise workloads, building and patching commodity engines internally incurs permanent fixed payroll and high opportunity cost. The architectural guardrail is **decoupled open-format storage + FinOps workload governance** so compute engines remain competitively replaceable at renewal; if verified high-growth usage still breaches the Build parity threshold, the comparison flips to Full Build.

3. **Anti-Reuse Objection — "Reusing Legacy Assets Disguises Sunk-Cost Bias and Imports Operational Debt"**
   - *Counter-Argument:* Preserving existing pipelines, orchestrators, or custom governance tools to reduce apparent Day-1 migration cost perpetuates brittle dependencies, high defect-remediation hours, and dual-run friction across the entire 3-to-5-year horizon.
   - *Rebuttal & Concession:* Agreed—historical investment is a sunk cost and carries zero weight in the decision. Every legacy candidate must pass an **ABM forward-cost test**: retain a component only when its verified forward maintenance + integration cost stays strictly below the amortized cost of clean replacement. Failing legacy modules are scheduled for phased retirement rather than forced reuse.

4. **Shared Blind Spot — "Headcount Reallocation Mistaken for Cash Savings & Unresolved Accounting Impact"**
   - *Counter-Argument:* Business cases routinely claim OPEX savings from commercial automation without reducing payroll, or assume Build engineering labor can be capitalized uniformly without Finance validation.
   - *Guardrail:* Model internal labor savings strictly as **redeployed capacity (opportunity cost)** unless formal headcount reduction/avoidance is authorized, and freeze final financial comparison until Corporate Finance certifies CAPEX/OPEX treatment.

### 3.2 Explicit Boundary Conditions & Falsification Triggers
- **Condition Invalidating Hybrid Reuse in Favor of Commercial Buy:** Proprietary differentiation is confined to downstream BI/reporting rather than core pipelines/governance, shortlisted turnkey platforms accept enforceable renewal caps and open-format data exit terms, and internal platform SRE hiring is frozen or fully absorbed by higher-value product backlogs.
- **Condition Invalidating Hybrid Reuse in Favor of Full Build:** Projected steady-state consumption and licensing fees exceed fully loaded internal build + raw infrastructure TCO across the evaluation horizon (including risk premium), OR binding sovereign residency, ultra-low-latency, or proprietary IP constraints cannot be met contractually or technically by managed commercial engines.
- **Condition Invalidating Reuse Sub-Scope (Hybrid Greenfield Pivot):** Legacy asset audit reveals defect rates, schema coupling, or End-of-Life dependencies whose remediation cost exceeds clean re-implementation; the recommendation narrows from Hybrid Reuse to Hybrid Modular Build/Buy with scheduled legacy decommissioning.

### 3.3 Pruned Non-Flipping Details (Deferred Out of Executive Gate)
To protect CTO and Procurement VP decision bandwidth, operational details that **cannot flip the strategic delivery model** are explicitly deferred to post-gate implementation design:
- Granular UI/UX preferences across BI or notebook front-ends;
- Long-tail low-volume connector counts beyond top core operational sources;
- Team-level sprint methodology, internal coding conventions, or non-critical DevOps utility selection;
- Secondary reporting dashboards not linked to core SLA or regulatory mandates.

---

## 4. Missing-Input Verification Checklist & Conditional Forks (`open_fork`)

Because enterprise-specific quantitative inputs are unprovided, five decision-flipping unknowns are structured as formal conditional forks (`open_fork`). No binding award proceeds until these forks resolve into verified data or formally accepted contractual boundaries.

### 4.1 Conditional Forks Register (`open_fork`)

| Fork ID | Unverified Input (`[TBD / Verification Needed]`) | Branch A Threshold → Resulting Choice | Branch B Threshold → Resulting Choice | Minimal Verification Artifact & Owner |
| :--- | :--- | :--- | :--- | :--- |
| **`open_fork-1` Consumption Elasticity & Scale** | Current & projected 3–5 yr data volume (TB/PB), query concurrency, peak/average compute ratio, and vendor usage rate cards (`[TBD / Verification Needed]`) | **Branch A (High Predictable Scale):** Verified multi-year variable commercial compute + egress TCO exceeds fully loaded internal Build + raw cloud TCO beyond enterprise hurdle rate → **Flip toward Full Build (or narrow managed footprint to non-compute tiers).** | **Branch B (Elastic / Moderate Scale):** Managed variable cost stays within or below fully loaded internal run-rate under base & stress growth scenarios → **Retain Hybrid Reuse or Commercial Buy.** | 12-month cloud/warehouse telemetry export + 3-scenario workload forecast + vendor rate-card stress simulation. **Owner:** Data Engineering & FinOps + Procurement. |
| **`open_fork-2` Differentiation & Coupling** | Proportion of workloads requiring custom pipelines, bespoke ML/semantic IP, or strict regulatory/sovereignty controls (`[TBD / Verification Needed]`) | **Branch A (Low Differentiation):** Core requirements match standard enterprise analytics/BI with no bespoke engine/pipeline IP → **Flip toward Turnkey Commercial Buy** (conditional on `open_fork-5` exit terms). | **Branch B (Material Differentiation):** Proprietary domain pipelines, semantic governance, or bespoke compliance rules represent durable competitive or regulatory requirements → **Retain Hybrid Reuse (or Full Build if coupled to engine internals).** | Domain workload inventory classifying commodity vs. differentiating pipelines & regulatory control matrix. **Owner:** CTO Office, Domain Leads & InfoSec. |
| **`open_fork-3` Legacy Asset Viability** | Forward defect-remediation hours, technical debt, End-of-Life status, and interface cleanliness of existing platform components (`[TBD / Verification Needed]`) | **Branch A (High Debt / Coupled Legacy):** Audited forward ops + integration cost of legacy modules exceeds amortized replacement cost → **Prune Reuse; pivot to Hybrid Greenfield (Modular Buy + Clean Build) or Full Buy.** | **Branch B (Modular Healthy Core):** Targeted internal domain/governance assets pass defect and decoupling thresholds → **Confirm Hybrid Reuse scope for qualifying modules only.** | ABC ticket/incident log audit (excluding sunk spend) + architecture decoupling assessment per legacy module. **Owner:** Platform Engineering Lead. |
| **`open_fork-4` Engineering Capacity & Opportunity Cost** | Available senior platform/SRE FTEs, fully loaded compensation rates, hiring lead time, and value of displaced product/AI roadmap (`[TBD / Verification Needed]`) | **Branch A (Severe Capacity Constraint):** Hiring/ramp lag breaches business deadlines OR displaced product backlog opportunity cost exceeds commercial license premium → **Disqualify Full Build; select Commercial Buy or low-ops Hybrid.** | **Branch B (Available Platform Capacity):** Funded, skilled SRE/platform engineering capacity exists without delaying higher-ROI initiatives → **Hybrid Reuse and Full Build remain viable.** | HR/Engineering fully loaded rate table, hiring funnel lead times, and CTO roadmap opportunity-cost ranking. **Owner:** CTO & Finance Business Partner. |
| **`open_fork-5` Commercial Exit, Committed Spend & Accounting** | Active multi-year contract expiry/penalties, vendor willingness to sign renewal caps & open-format egress SLAs, and Finance CAPEX/OPEX policy (`[TBD / Verification Needed]`) | **Branch A (Unbounded Lock-In / Severe Renewal Risk):** Shortlisted commercial suites reject renewal price caps, open-table storage portability, or capped exit/egress fees → **Block Turnkey Buy; mandate decoupled Hybrid Reuse or Full Build.** | **Branch B (Enforceable Guardrails):** Vendors accept open-format storage, capped renewal escalations, and bounded exit costs; committed-contract wind-down aligns with phased migration → **Commercial Buy & Hybrid Reuse remain commercially viable.** | Active contract obligation schedule + Vendor RFI redline matrix (Legal/Procurement) + Finance CAPEX/OPEX memo. **Owner:** VP of Procurement, Legal & Corporate Finance. |

### 4.2 Consolidated Verification Checklist & Gate-Exit Criteria
- [ ] **Workload & ABC Audit Complete:** Verified 12-month activity volumes, incident root causes, and growth scenarios across all 5 ABC cost pools (`[TBD / Verification Needed]`).
- [ ] **Committed-Contract Schedule Reconciled:** Exact expiry dates, minimum spend commits, and early-termination penalties mapped to dual-run transition timing (`[TBD / Verification Needed]`).
- [ ] **Standardized Vendor RFI & Exit Redlines Returned:** Normalized 6-stage TCO quotes under identical scope/SLA/growth curves, including written positions on open-table storage, egress fees, and Year-3+ renewal caps (`[TBD / Verification Needed]`).
- [ ] **Legacy Reuse Go/No-Go Scorecard Completed:** Module-level forward-cost vs. replacement-cost determination stripping out all sunk costs (`[TBD / Verification Needed]`).
- [ ] **Corporate Finance Accounting Opinion Issued:** Formal written determination on CAPEX/OPEX, software capitalization, and cloud hosting treatment (`[TBD / Verification Needed]`).
- **Gate-Exit Rule:** Final model selection proceeds to approval only when all five `open_fork` items are resolved with auditable source artifacts—or where an unresolved risk is explicitly accepted via contractual cap or contingency reserve signed by CTO and Procurement VP.

---

## 5. Slide-by-Slide Page Blueprint (6 Main Slides + Backup Appendix)

### 5.1 Deck Architecture & Visual Governance Standards
- **Main vs. Backup Segregation:** The 6 Main slides carry exclusively the decision-driving argument chain (Claim → Evidence/Mechanism → Tradeoff/Guardrail → Verification Ask). Conceptual glossaries, raw RFI checklists, ABC dictionaries, and post-verification quantitative templates sit behind a divider in the Backup Appendix.
- **Visual Diversity & Restraint:** Six completely distinct primary visual archetypes across the 6 Main slides (zero consecutive repeats; maximum 16.7% share per visual form). Monochrome black/charcoal/gray/white structural palette (`#000000 / #333F48 / #505050 / #F2F2F2 / #FFFFFF`) with 10–15% fixed semantic accent (Blue = recommended architectural focus / decision boundary; Red = high lock-in, failure risk, or consequence of inaction). Only 1–2 focal elements carry accent color per slide.
- **No Fabricated Quantitative Charts:** Because baseline dollar and volume inputs are `[TBD / Verification Needed]`, Main slides use structural, architectural, triage, and driver-flow visuals rather than fabricated bar or waterfall charts. Quantitative TCO and sensitivity charts are formally templated in Backup for immediate population upon Gate Close.
- **Copy Density & Orthogonality:** Single claim per slide; opinion-driven headline + concise takeaway subtitle (zero internal IDs or chart names in slide headers/kickers); target lean scannable copy (≤120–150 words visible per slide); zero fact duplication on a page; strict 2D matrix orthogonality (single pure dimension per row/column; no compound pipe-joined rows; ≥8px vertical clearance between status pills and body text; ≥9pt minimum font floor across all labels).

---

### 5.2 Main Deck Blueprint (Slides 1–6)

#### Slide 1: Executive Thesis & Platform Ownership Boundary
- **Section:** `Main`
- **Slide Header (Opinion Headline):** Hybrid Reuse Outperforms Pure Build and Pure Buy by Decoupling Commodity Infrastructure from Proprietary Data Assets
- **Subtitle (Scope & Conditionality):** Architectural and commercial boundary model across a uniform `[TBD]` 3–5 yr lifecycle; binding selection gated on 5 baseline verifications
- **Single Claim Answered:** Where should the enterprise draw the Build vs. Buy vs. Reuse boundary across the enterprise data stack, and why does Hybrid Reuse serve as the working default?
- **Primary Visual Recommendation:** **Layered Architecture Frame (`ui.architecture_frame`)** — 4 horizontal stacked tiers (Top-to-Bottom: 4. Domain Analytics, Semantics & ML; 3. Governance, Catalog & Access Policy; 2. Compute, Storage & Query Engine; 1. Ingestion & Core Connectors) with a highlighted open-standard decoupling interface (Blue accent line: open table format + portable metadata contract) separating Tiers 1–2 (Managed Commercial Buy zone, monochrome light gray) from Tiers 3–4 (Internal Reuse / Selective Build zone, charcoal framed). Red warning badge on a single focal point highlighting the "Proprietary Lock-In & Integration Boundary." Accompanied at top/bottom by a compact 3-item **Boundary KPI Strip** (`Lifecycle Horizon: [TBD]` | `Verified Cost Baseline: [TBD]` | `Decision Gate Status: Pre-Commitment`). *(Strictly qualitative layer representation—no fabricated cost-share encodings.)*
- **Visible-Copy Outline:**
  - *Tier 4 — Domain Analytics, Semantic Models & ML:* Retain/Build internally; encodes proprietary business logic and regulatory nuance.
  - *Tier 3 — Metadata Governance & Security Policy:* Reuse healthy internal controls / build unified policy plane; avoids multi-vendor governance fragmentation.
  - *Decoupling Interface (Focal Accent):* Open table formats + decoupled storage + portable orchestration contract preserve Year-3 replacement leverage.
  - *Tier 2 — Compute & Storage Engine:* Procure managed commercial service; captures multi-tenant scale while avoiding undifferentiated SRE toil.
  - *Tier 1 — Standard Ingestion & Observability:* Procure commodity connectors; build custom adapters only for bespoke core operational systems.
  - *Takeaway Footnote:* Working default remains conditional; verified workload scale, legacy debt, or vendor exit refusals can trigger pivot to Buy or Build.
- **Evidence / Verification Dependency:** Depends on `open_fork-2` (differentiation split) and `open_fork-3` (legacy Tier 3/4 module health).

#### Slide 2: Multi-Dimensional Tradeoff Comparison (Build vs. Buy vs. Hybrid Reuse)
- **Section:** `Main`
- **Slide Header (Opinion Headline):** Pure Build Traps Engineering Capacity While Pure Buy Concentrates Renewal Risk; Hybrid Shifts Risk to Integration Governance
- **Subtitle (Comparability Basis):** Normalized across identical domain scope, SLA tiers, security controls, and `[TBD]` growth horizon; non-commensurable tradeoffs shown without artificial composite scores
- **Single Claim Answered:** How do Full Build, Commercial Buy, and Hybrid Reuse differ across structural cost, velocity, architectural control, lock-in, and risk ownership?
- **Primary Visual Recommendation:** **Parallel Multi-Dimensional Comparison Matrix (`ui.dimension_compare`)** — 3 parallel option columns (`Full Build` | `Commercial Buy` | `Hybrid Reuse`) × 5 strictly orthogonal single-dimension rows (`Cost Predictability`, `Time-to-Value & Opportunity Cost`, `Architectural Control & IP`, `Exit Portability & Lock-In`, `Primary Failure Mode & Risk Bearer`). Single-attribute status pills per cell with ≥8px breathing clearance; blue column frame highlighting `Hybrid Reuse` as working benchmark; red semantic badges reserved strictly for the two structural extremes (`High SRE Opportunity Cost` in Build; `High Renewal & Egress Lock-In` in Buy). No row echoes column headers; zero compound rows.
- **Visible-Copy Outline:**
  - *Row 1 — Cost Structure:* Build = High fixed payroll + raw infra | Buy = Low Day-1, elastic usage & renewal escalation risk | Hybrid = Managed variable base + targeted engineering.
  - *Row 2 — Speed & Opportunity Cost:* Build = Slowest launch; diverts senior engineers from product roadmap | Buy = Fastest Day-1; minimal infra FTEs | Hybrid = Moderate ramp; focuses engineers on domain IP.
  - *Row 3 — Control & Differentiation:* Build = Full engine & roadmap control | Buy = Constrained to vendor roadmap & proprietary abstractions | Hybrid = High domain/governance control; delegated commodity engine.
  - *Row 4 — Lock-In & Exit Portability:* Build = Minimal vendor lock-in; high key-person bus factor | Buy = Highest switching, dialect-rewrite & egress lock-in | Hybrid = Bounded lock-in if open-table & exit SLAs are enforced.
  - *Row 5 — Failure Mode & Owner:* Build = Infrastructure toil stalls delivery (CTO) | Buy = Usage sprawl & renewal squeeze (Procurement/Finance) | Hybrid = Integration glue tax erases savings (Joint CTO/Procurement).
- **Evidence / Verification Dependency:** Qualitative structural comparison; evidence-asymmetry audit required across vendor quotes and internal estimates (`open_fork-1`, `open_fork-4`, `open_fork-5`).

#### Slide 3: Full 6-Stage Lifecycle TCO Boundary & Relevant Cost Mechanics
- **Section:** `Main`
- **Slide Header (Opinion Headline):** Relevant Cash-Flow Divergence Hinges on Steady-State Consumption Scaling, Opportunity Cost, and Exit Friction—Not Day-1 Quotes
- **Subtitle (Costing Discipline):** 6-stage lifecycle TCO boundary combined with Relevant Costing and Activity-Based Costing (ABC) filters; quantitative dollar pools marked `[TBD]` pending audit
- **Single Claim Answered:** Which lifecycle cost stages and operational drivers actually alter decision cash flows across options, and which costs must be excluded or isolated?
- **Primary Visual Recommendation:** **Asymmetric Dual-Visual Split (65% Focal Left / 35% Context Right)** —
  - *Focal Left (65%):* **6-Stage Lifecycle Flow (`ui.chevron_flow`)** mapping Stages 1 through 6 (`1. Acquire/Build` → `2. Transition & Dual-Run` → `3. Steady-State Run & Consumption` → `4. Change & Compliance` → `5. Integration & Oversight` → `6. Exit & Decommission`) with concise ABC driver callouts beneath each stage. Only the **two decisive divergence stages** carry semantic focus color: Stage 3 (Blue focal: variable compute scaling vs. fixed SRE toil) and Stage 6 (Red focal: data egress, dialect rewrite, renewal leverage); remaining four stages stay monochrome charcoal/gray.
  - *Context Right (35%):* **Relevant Costing & Accounting Filter Panel** (muted gray vertical stack) cleanly contrasting **Decision-Relevant (Included)** (`Incremental Cash`, `Avoidable Spend`, `Engineering Opportunity Cost`) vs. **Excluded / Boundary-Managed** (`Sunk Legacy Spend — Excluded`, `Committed Contracts — Migration Timing Only`, `CAPEX/OPEX Split — Pending Finance Opinion`).
- **Visible-Copy Outline:**
  - *Stage 1 (Acquire/Build):* Initial setup, architecture, or licensing — `[TBD]`; frequently over-weighted relative to 3–5 yr total cash impact.
  - *Stage 2 (Transition & Dual-Run):* Backfill, refactoring, and overlapping legacy contract costs driven by committed expiry dates (`[TBD]`).
  - *Stage 3 (Steady-State Run — Focal):* Compute/storage growth, query concurrency, and 24x7 SRE incident volume; primary TCO divergence driver (`[TBD]`).
  - *Stage 4 (Change & Compliance):* Schema evolution, CVE patching, and audit controls; ABM test prevents extrapolating fixable legacy defects.
  - *Stage 5 (Integration & Oversight):* Multi-vendor SLA governance, FinOps, and cross-layer glue maintenance; key hidden cost in Hybrid (`[TBD]`).
  - *Stage 6 (Exit & Portability — Focal):* Egress charges, proprietary query rewrites, and termination terms; governs Year-3+ commercial leverage (`[TBD]`).
  - *Context Filter:* Exclude historical sunk spend; count staff reallocation as opportunity cost unless headcount drops; route CAPEX/OPEX formally to Corporate Finance.
- **Evidence / Verification Dependency:** Requires audited ABC activity baselines (`open_fork-1`, `open_fork-3`), committed contract schedule (`open_fork-5`), and Corporate Finance accounting sign-off.

#### Slide 4: Conditional Decision Rules & Model-Flip Thresholds
- **Section:** `Main`
- **Slide Header (Opinion Headline):** Four Verifiable Architectural and Commercial Thresholds Govern Whether Buy or Build Overrides the Hybrid Default
- **Subtitle (Decision Routing):** Mutually exclusive conditional routing rules linking verified `open_fork` outcomes to architectural selection and governance sign-off
- **Single Claim Answered:** Under what exact, testable threshold conditions should leadership pivot away from Hybrid Reuse to Commercial Buy or Full Build?
- **Primary Visual Recommendation:** **Mutually Exclusive Conditional Triage Flow (`ui.triage_flow`)** — 3 horizontal mutually exclusive routing lanes (`IF Verified Condition & Flip Threshold` → `THEN Architectural & Commercial Route` → `Governance & Procurement Sign-Off`):
  - *Lane 1 (Monochrome Neutral):* Pivot to **Commercial Buy**
  - *Lane 2 (Blue Accent Focus):* Confirm **Hybrid Reuse (Working Default)**
  - *Lane 3 (Monochrome / Red-Bordered Scale/Control Trigger):* Pivot to **Full Build**
  - Vertically aligned sign-off column distinguishing CTO architectural sign-off and Procurement/Finance commercial sign-off per lane.
- **Visible-Copy Outline:**
  - *Lane 1 — Commercial Buy Trigger:* **IF** domain differentiation is low (`open_fork-2`) + engineering capacity is severely constrained (`open_fork-4`) + vendor accepts renewal caps & open-format exit SLAs (`open_fork-5`) → **THEN** adopt Turnkey Managed Buy → **Sign-Off:** Procurement locks multi-year price/egress ceilings; CTO validates integration boundary.
  - *Lane 2 — Hybrid Reuse Trigger (Focal):* **IF** commodity infra separates cleanly from proprietary pipelines/governance + healthy legacy modules pass forward-cost test (`open_fork-3`) + usage cost stays below Build parity (`open_fork-1`) → **THEN** deploy Modular Managed Core + Internal Reuse/Build → **Sign-Off:** Joint CTO/Procurement open-table architecture standard & vendor-count cap.
  - *Lane 3 — Full Build Trigger:* **IF** sustained workload scale pushes commercial usage TCO above fully loaded Build TCO + risk hurdle (`open_fork-1`), OR hard sovereign/latency/IP constraints block commercial engines, AND funded SRE talent is available (`open_fork-4`) → **THEN** execute Open-Stack Internal Build → **Sign-Off:** CTO commits multi-year platform staffing; Finance confirms capitalization & run-rate budget.
- **Evidence / Verification Dependency:** Directly operationalizes all five conditional forks (`open_fork-1` through `open_fork-5`).

#### Slide 5: Principal Counter-Arguments & Structural / Commercial Guardrails
- **Section:** `Main`
- **Slide Header (Opinion Headline):** Hybrid Reuse Survives Its Three Primary Failure Modes Only Through Enforced Interface Standards and Pre-Award Contract Caps
- **Subtitle (Risk & Counter-Argument Stress Test):** Mapping uncontrolled failure mechanisms directly to binding architectural and procurement guardrails prior to award
- **Single Claim Answered:** Why do hybrid and commercial platform programs fail in practice, and what enforceable guardrails neutralize those failure modes?
- **Primary Visual Recommendation:** **As-Is Failure Mode vs. To-Be Guardrailed Architecture Comparison (`ui.as_is_to_be`)** — Left panel (monochrome with red risk accent markers) lists 3 concrete uncontrolled failure mechanisms; horizontal directional connectors map 1-to-1 to Right panel (monochrome with blue guardrail focus markers) detailing enforceable CTO + Procurement controls. Avoids flat text-card stacking.
- **Visible-Copy Outline:**
  - *Pair 1 — Integration Glue Tax:* **Uncontrolled Failure:** Unchecked multi-vendor sprawl creates brittle custom glue, fragmented security, and SLA finger-pointing → **Enforced Guardrail:** Cap decoupled infrastructure vendors, enforce single catalog/IAM plane, and mandate open-table interface standards before onboarding.
  - *Pair 2 — Consumption Sprawl & Renewal Squeeze:* **Uncontrolled Failure:** Unmonitored query spikes and proprietary storage lock-in drive runaway OPEX and weak Year-3 renegotiation leverage → **Enforced Guardrail:** Pre-award Procurement redlines requiring consumption circuit-breakers, annual renewal escalation caps, and capped/zero-penalty open-format data exit.
  - *Pair 3 — Legacy Sunk-Cost Trap & Dual-Run Leakage:* **Uncontrolled Failure:** Reusing defect-heavy legacy modules out of sunk-cost attachment and renewing overlapping tools extend costly dual-run windows → **Enforced Guardrail:** Enforce ABM forward-cost pass/fail gate per legacy module; sequence cutover to committed-contract expiry; freeze discretionary tool renewals.
- **Evidence / Verification Dependency:** Grounded in `open_fork-3` (legacy ABM gate) and `open_fork-5` (Procurement RFI redlines & committed contract schedule).

#### Slide 6: Phased Verification Gate & Tiered Executive Decision Ask
- **Section:** `Main`
- **Slide Header (Opinion Headline):** Approving a Timeboxed Joint Verification Gate Closes All Five Decision-Flipping Unknowns Before Binding Spend
- **Subtitle (Decision Close):** Phased governance ask separating immediate verification authorization from deferred platform award and companion Finance/Procurement controls
- **Single Claim Answered:** What exact decisions, owners, and sequencing are required now to move from conditional framework to an auditable final award?
- **Primary Visual Recommendation:** **Tiered Decision Ask (`ui.decision_ask`, `tiered` focus structure)** — strictly avoiding equal-weight tables:
  - **Top P0 Primary Focus Card (Blue frame + Red-bordered Consequence of Inaction box):** Authorize Joint Architecture & Commercial Verification Gate to close `open_fork-1` through `open_fork-5`.
  - **Middle P1 Companion Authorizations Card (Muted Gray):** Two parallel enabling actions (Finance accounting determination; discretionary renewal freeze).
  - **Bottom Lightweight Coordination Strip:** Three workstream execution owners + milestone sequence (`Baseline Freeze` → `5-Fork Audit & RFI` → `TCO Stress Model` → `Final Selection Gate`).
- **Visible-Copy Outline:**
  - *P0 Primary Decision:* **Matter & Recommendation:** Authorize Joint Verification Gate to collect audited workload telemetry, ABC ops baselines, legacy module health scores, and redlined vendor RFIs before selecting Build, Buy, or Hybrid Reuse. **Owners:** CTO & VP of Procurement. **Target Deadline:** `[TBD / Verification Needed]`.
  - *P0 Consequence of Inaction (Red Box):* Premature Build award locks multi-year fixed payroll and delays roadmap; premature Buy award locks unpriced usage growth and high exit switching costs.
  - *P1 Companion Authorizations:* (1) Corporate Finance issues formal CAPEX/OPEX & software capitalization memo (`[TBD]`); (2) Procurement freezes discretionary overlapping data-tool renewals above `[TBD]` materiality threshold during gate.
  - *Coordination & Exit Gate:* Data Engineering (ABC & legacy audit) · Legal/InfoSec (exit/residency clauses) · Domain Leads (differentiation & SLAs) → Reconvene for final quantitative TCO selection once all 5 forks close.
- **Evidence / Verification Dependency:** Formalizes P0/P1 governance actions and locks gate-exit rule from Section 4.2.

---

### 5.3 Backup Appendix (`section: "backup"` — Separated by Backup Divider)
The following reference and verification exhibits are intentionally segregated into Backup so the Main deck maintains high argumentative density:
1. **Backup B1 — Relevant Costing & ABC Activity Dictionary:** Formal definitions of Sunk, Committed, Incremental, Avoidable, and Opportunity Costs alongside the 5-pool ABC driver taxonomy and ABM defect-remediation audit criteria.
2. **Backup B2 — Corporate Finance Accounting Determination Questionnaire:** Structured checklist for formal accounting sign-off on internal software capitalization thresholds, cloud hosting implementation costs, multi-year prepaid SaaS schedules, and depreciation/amortization impacts.
3. **Backup B3 — Procurement RFI & Contractual Exit-Portability Redline Matrix:** Standardized vendor evaluation template requiring normalized 6-stage TCO quotes, compute/storage unit rate schedules, annual renewal escalation caps, data egress pricing, proprietary dialect disclosure, and termination transition assistance.
4. **Backup B4 — Post-Verification Quantitative TCO & Sensitivity Chart Templates (`[TBD — Unpopulated Pending Gate Close]`):** Pre-specified quantitative chart blueprints ready to populate once verified enterprise baselines arrive:
   - *6-Stage Lifecycle TCO Stacked Comparison* (Full Build vs. Commercial Buy vs. Hybrid Reuse, base scenario with range whiskers);
   - *Driver Sensitivity & Break-Even Chart* (testing TCO crossover across data growth rate, query concurrency multiplier, internal fully loaded FTE rate, and Year-3 renewal escalation).
5. **Backup B5 — Deferred Operational Details Backlog:** Non-flipping technical and operational items pruned from the executive gate (BI front-end preferences, long-tail connectors, team sprint standards) queued for post-selection design.

---

## 6. Pre-Delivery Governance & Quality Verification Checklist

Prior to generating final presentation slides or distributing this executive plan, confirm every gate below:

1. **Argumentative Structure & Headline Discipline:** Every slide title states a single, falsifiable executive judgment backed solely by that slide's evidence; zero unverified assumptions are smuggled into top-level claims as settled facts.
2. **Voice & Executive Prose Compliance:** Zero first-person pronouns ("I / we / our / us"), zero direct audience address ("you / your / please"), zero colloquialisms or empty buzzwords, and zero presenter meta-narration in any visible slide text or executive prose.
3. **Fact, Assumption & Accounting Fidelity:** Zero fabricated financial figures, volumes, durations, or headcounts; every missing enterprise baseline is tagged `[TBD / Verification Needed]` with explicit decision-flip logic; CAPEX/OPEX conclusions remain explicitly delegated to Corporate Finance.
4. **Visual Orthogonality, Diversity & Restraint:** Six distinct primary visual structures across the 6 Main slides (zero consecutive reuse; no visual >35% share); no quantitative charts drawn without verified data; strict 2D single-dimension orthogonality on Slide 2; tiered P0/P1 hierarchy on Slide 6 (no equal-weight decision table); monochrome structural base with 10–15% fixed semantic blue/red focus; zero text overlap and ≥9pt legibility floor confirmed via rendered page inspection.
5. **Actionable Decision Close:** The final section and Slide 6 state clearly what must be authorized now, the explicit consequence of inaction, accountable executive owners, companion Finance/Procurement controls, and gate-exit verification criteria.
