# Executive Report Plan: Enterprise Data Platform Build vs. Buy vs. Hybrid Reuse

**Target Audience:** Chief Technology Officer (CTO) & Vice President of Procurement  
**Communication Objective:** Comparative architectural and total cost of ownership (TCO) decision analysis  
**Current Analytical Readiness:** Conditional Recommendation — Pre-Commitment Verification Required (Enterprise baseline spend, workload scale, engineering capacity, and vendor RFP quotes remain `[TBD / Verification Needed]`)

---

## 1. Executive Conclusion & Decision Ask

### Core Judgment (Conditional Working Thesis)
**Hybrid Reuse—combining commercial managed services for commoditized storage, elastic compute, and standard connectors with an internally governed open-standard metadata, security, and FinOps control plane—represents the baseline optimal strategy for balancing 3–5-year TCO predictability, architectural autonomy, and commercial renewal leverage.** This judgment holds strictly as a working hypothesis subject to verified enterprise baselines; it flips to **Managed Buy** if launch urgency or platform-engineering scarcity breaches minimum viability thresholds, and flips to **Selective Open-Source Build** only if hard regulatory isolation mandates or extreme steady-state scale overcome fixed engineering maintenance overhead.

- **Why Full Custom Build Fails as Default:** Lower nominal cloud infrastructure unit prices mask a high fixed engineering payroll floor, continuous 24/7 operational toil (upgrades, patching, incident recovery), key-person retention risk, and delayed business value realization (`[TBD / Verification Needed]` quarters of build runway).
- **Why Full Commercial Buy Fails as Default:** Turnkey SaaS/PaaS compresses Year-1 time-to-value and transfers infrastructure SLA liability to the vendor, but uncapped consumption pricing and proprietary storage/metadata formats create severe Year-3+ renewal asymmetry and punitive exit costs.
- **Boundary Condition for Hybrid Reuse:** Hybrid outperforms only when open table and catalog standards genuinely cap compute switching costs and internal engineering stays confined to thin governance and semantic abstractions. Without strict scope boundaries, Hybrid degrades into a **"double tax"**: commercial software bills combined with bloated custom glue-code maintenance and split SLA accountability.

### Tiered Decision Ask & Next-Step Arrangement

#### P0 — Primary Decision Required
- **Decision Matter & Options:**
  - *Option 1 (Recommended):* Endorse **Hybrid Reuse** as the conditional reference architecture and authorize a time-boxed **`[TBD / Verification Needed — Target Sprint Duration]` Pre-Commitment Verification & Dual-Track RFP Gate** prior to binding contract signature or permanent platform-team expansion.
  - *Option 2:* Authorize immediate single-vendor **Managed Buy** procurement (bypassing open-seam architectural benchmarking).
  - *Option 3:* Charter an immediate **Full Custom Build** program on self-managed open-source infrastructure.
- **Impact of Non-Decision:** Uncoordinated point-tool renewals entrench fragmented spend and proprietary lock-in; ad-hoc engineering builds accumulate unbudgeted maintenance debt; delayed RFP initiation compresses Procurement's commercial leverage ahead of existing contract expiration windows (`[TBD / Verification Needed]`).
- **Accountable Owners:** CTO (Architectural & Technical Fitness Gate) and Procurement VP (Commercial RFP & Exit-Clause Gate).
- **Decision Deadline:** `[TBD / Verification Needed — Target Executive Gate Date]`.

#### P1 — Parallel Supporting Authorizations
1. **Architecture & Reuse Fitness Mandate:** Authorize Enterprise Architecture to audit existing internal data assets against zero-based technical fitness criteria and execute a bounded open-table portability proof-of-concept within a capped spend ceiling (`[TBD / Verification Needed]`).  
   - *Accountable Owner:* CTO Office / Enterprise Architecture | *Target Completion:* `[TBD / Verification Needed]`.
2. **Commercial RFP & Guardrail Mandate:** Authorize Procurement to issue a normalized 5-year TCO RFP covering baseline, burst, and exit scenarios, embedding mandatory open-format portability, annual price-escalation caps, egress-cost limits, and termination-assistance SLAs as bid qualification gates.  
   - *Accountable Owner:* Procurement VP | *Target Completion:* `[TBD / Verification Needed]`.

#### Cross-Functional Coordination Inputs
- **FP&A & FinOps:** Deliver As-Is platform spend baseline, fully loaded engineering FTE rate card (including SRE/on-call burden), and parameterized 3–5-year TCO crossover sensitivity model (`[TBD / Verification Needed]`).
- **CISO & Legal:** Publish binding data-residency/sovereignty classification memo and standard contractual liability/termination-assistance terms (`[TBD / Verification Needed]`).

---

## 2. Analytical Framework, Principal Contradiction & Evidence Structure

### Scope Boundary & Strategic Option Definitions
Evaluation spans the full five-layer enterprise data platform stack—**(1) Storage & Table Format, (2) Ingestion & Integration, (3) Compute & Processing, (4) Orchestration, Governance & FinOps Control Plane, and (5) Semantic & AI/BI Serving**—rather than isolated point-tool swaps.

- **Full Build (Open-Source Assembly):** Self-managed open-source engines deployed on cloud IaaS or on-premises infrastructure; internal engineering owns deployment, scaling, security patching, HA/DR, connectors, and governance.
- **Full Buy (Integrated Commercial SaaS/PaaS):** Single-vendor or tightly bundled commercial cloud data platform providing integrated storage, compute, ingestion, and native governance under vendor SLA and consumption/capacity licensing.
- **Hybrid Reuse (Commercial Commodity Core + Custom Open-Standard Control Plane):** Commercial managed engines and connectors decoupled via open table and catalog formats (enabling independent storage ownership and compute substitution), paired with an internally owned governance, policy, semantic, and FinOps layer selectively reusing verified enterprise IAM, CI/CD, and cloud assets.

### Principal Contradiction (Working Hypothesis)
The governing decision tension is **not** upfront license expenditure versus nominal engineering salaries. The principal contradiction is **the structural trade-off between multi-year commercial/architectural control and upfront engineering opportunity cost across two distinct lifecycle regimes: Year-1 launch velocity versus Years-3–5 unit-economics and renewal leverage.**

- **Build** resolves Year-3+ vendor lock-in at the expense of severe Year-1 delay and permanent infrastructure-toil drag on scarce engineering capacity.
- **Buy** resolves Year-1 launch velocity and operational SLA risk at the expense of variable consumption volatility and weak renewal leverage once data pipelines entrench.
- **Hybrid Reuse** attempts to split the lifecycle horizontally—buying speed at the commoditized compute/connector layer while retaining structural exit leverage at the open storage/metadata boundary. Its viability hinges entirely on whether integration complexity stays below the commercial lock-in premium it eliminates.

### Reasoning Dependency Structure (Analytical Logic, Not Project Schedule)
```mermaid
flowchart TD
  G1["Gate 1: Regulatory, Sovereignty & Data-Residency Constraints [TBD]"]
  G2["Gate 2: Binding Launch Window & Delay Cost [TBD]"]
  G3["Gate 3: Dedicated Platform Engineering Capacity & Maturity [TBD]"]
  G4["Gate 4: 3–5-Yr Scale Trajectory vs. Normalized RFP & Loaded FTE TCO [TBD]"]
  G5["Gate 5: Vendor Exit-Clause Negotiability & Legacy Asset Fitness [TBD]"]
  D["Final Architectural & Procurement Selection (Hybrid vs. Buy vs. Build)"]

  G1 --> D
  G2 --> G4
  G3 --> G4
  G3 --> G5
  G4 --> D
  G5 --> D
```
- **Gate 1 (Non-Negotiable Elimination):** Air-gapped or strict sovereign mandates can eliminate multi-tenant SaaS Buy immediately regardless of TCO.
- **Gates 2 & 3 (Parallel Feasibility Filters):** Even if Gate 4 models superior Year-5 unit economics for Build or Hybrid, an insufficient engineering bench (Gate 3) or an unforgiving launch deadline (Gate 2) overrides pure cost minimization.
- **Gate 5 (Commercial & Reuse Reality Check):** If commercial vendors refuse enforceable open-format and renewal-cap terms, Full Buy becomes unacceptably exposed; if legacy internal assets fail technical fitness audits, "reuse" collapses into greenfield build cost.

### Orthogonal 5-Dimension Comparative Assessment
Each dimension evaluates a single non-overlapping attribute; enterprise-specific figures await verification.

| Pure Evaluation Dimension | Full Build (Open-Source Assembly) | Full Buy (Commercial SaaS/PaaS) | Hybrid Reuse (Commercial Core + Open Control Plane) |
|---|---|---|---|
| **3–5-Year TCO Trajectory** | High fixed FTE floor; lower marginal compute cost at extreme steady scale `[TBD]` | Low Year-1 entry; elevated variable consumption and Year-3+ renewal risk `[TBD]` | Moderate baseline; bounded variable upside via multi-engine portability `[TBD]` |
| **Year-1 Time-to-Value** | Slowest; extended infrastructure hardening and connector build runway `[TBD]` | Fastest; turnkey provisioning and pre-built enterprise connectors `[TBD]` | Phased; rapid commercial core launch followed by iterative governance layers `[TBD]` |
| **Architectural Portability** | Full source and runtime autonomy across infrastructure providers | Low; proprietary storage, dialects, and metadata raise exit friction | High at storage/catalog seam if open formats and portable SQL are enforced |
| **Internal Engineering Burden** | Continuous full-stack SRE, upgrades, security patching, and on-call load | Minimal infrastructure toil; operational availability shifted to vendor SLA | Moderate; requires senior architects for seam governance and FinOps, zero engine ops |
| **Commercial Renewal Leverage** | No platform-vendor renewal squeeze; exposed primarily to base cloud IaaS rates | Weakest post-entrenchment unless price caps and exit terms lock pre-award | Strongest; credible compute-engine substitution caps incumbent renewal pricing |

### Evidence & Modeling Separation (Zero-Fabrication Discipline)
- **Verified Structural Mechanics (Basis for Current Framework):** Commercial consumption pricing shifts cost risk to workload governance; custom distributed systems carry permanent non-linear maintenance overhead; open storage formats decouple data gravity from compute lock-in only when query dialects and orchestration remain portable.
- **As-Is Baseline (Unverified — Required Before Commitment):** Current annual data platform TCO, license-to-cloud ratio, storage/compute volumes and annual growth rate, build-vs-run engineering FTE split, incident SLA history, and contract renewal calendar — all `[TBD / Verification Needed]`.
- **Intervention Assumptions (Must Hold for Target State):** Mandatory enforcement of open table/metadata formats; automated FinOps budget quotas and query circuit-breakers; zero-based retirement of non-conforming legacy assets; pre-signature binding commercial exit protections.
- **To-Be Target Outcomes (Conditional Projections, Not Verified Facts):** Predictable 3–5-year TCO within an agreed variance ceiling (`[TBD / Verification Needed]`), credible vendor substitution path without full data re-platforming, and engineering allocation shifted from infrastructure maintenance toward domain data/AI products (`[TBD / Verification Needed]`).

---

## 3. Key Risks, Dissenting Views & Boundary Conditions

### Steel-Manned Counter-Arguments & Explicit Concessions

1. **Dissent 1 (Pro-Buy Speed & Simplicity Case): "Hybrid Introduces Integration Fragility and Double Cost Without Proven Savings."**
   - *Core Argument:* Stitching commercial engines to custom governance/orchestration layers multiplies integration seams, creates multi-vendor SLA finger-pointing during outages, and consumes scarce senior architects who could deliver revenue-facing analytics faster on an all-in commercial platform.
   - *Rebuttal & Boundary Concession:* Valid whenever internal platform-engineering depth is shallow or business deadlines are compressed. **Explicit Boundary:** Hybrid is rejected automatically if verified dedicated platform engineering capacity falls below `[TBD / Verification Needed — Minimum Viable Bench]` or if the hard production deadline is shorter than `[TBD / Verification Needed — Hybrid Minimum Launch Window]`. Under either condition, strategy flips to **Managed Buy fortified with pre-negotiated open-format exit clauses**.

2. **Dissent 2 (Pro-Build Scale & Sovereignty Case): "Commercial Markups Compound Unacceptably at Scale and Violate Strict Control Mandates."**
   - *Core Argument:* At sustained high compute concurrency or under strict sovereign/air-gapped compliance, commercial SaaS premiums compound annually while multi-tenant control planes fail regulatory audits. Building on mature open-source engines amortizes fixed engineering payroll across massive volume.
   - *Rebuttal & Boundary Concession:* Valid above verified economic scale or under hard isolation mandates. **Explicit Boundary:** Strategy flips to **Selective Open-Source Build** if CISO/Legal confirms non-negotiable air-gap/sovereign prohibitions against managed cloud services, OR if normalized 5-year RFP models show commercial markup exceeding fully loaded internal build + SRE + migration cost by more than `[TBD / Verification Needed — Risk-Adjusted Hurdle %]` with an already staffed senior infrastructure bench.

3. **Dissent 3 (Procurement Skepticism): "Open Table Formats Alone Do Not Eliminate Vendor Lock-In."**
   - *Core Argument:* Open storage files (such as Iceberg or Delta) solve file-level portability, yet proprietary SQL extensions, vendor-native workflow orchestrators, embedded BI bindings, and cloud network egress fees still prevent realistic vendor switching at renewal time.
   - *Rebuttal & Boundary Concession:* Fully conceded. Technical openness is necessary but insufficient. **Mandatory Safeguard:** Architecture must enforce ANSI-SQL/portable orchestration standards at the control seam, while Procurement locks in contractual annual renewal-escalation caps, egress-cost caps/waivers, and `[TBD / Verification Needed]`-day termination-assistance SLAs **before initial contract execution**, when buyer leverage is highest.

4. **Dissent 4 (Technical Debt / Sunk-Cost Trap): "'Hybrid Reuse' Often Preserves Brittle Legacy Systems Under a Modern Label."**
   - *Core Argument:* Extending legacy ETL pipelines, aging on-premises clusters, or bespoke internal scripts to avoid write-offs imports high failure rates and security debt into the new platform.
   - *Rebuttal & Boundary Concession:* Valid failure mode. **Mandatory Safeguard:** Every candidate legacy asset must pass a zero-based technical fitness gate (cloud-native API support, security/compliance conformance, and verified 3-year maintenance cost strictly lower than commercial replacement). Assets failing audit are decommissioned rather than wrapped.

### Structural Risk Register & Containment Guardrails
- **Consumption Cost Runaway (Buy & Hybrid):** Mitigate via mandatory FinOps auto-suspend policies, workspace query quotas, chargeback/showback attribution, and committed-use discount tiers capped by contractual burst protections.
- **Seam Accountability Gap (Hybrid):** Mitigate via explicit RACI separating vendor engine availability SLAs from internal pipeline/governance SLAs, backed by unified observability across the boundary.
- **Hidden Build Maintenance Creep (Build & Hybrid):** Mitigate by tracking full engineering build-vs-run ratio quarterly and enforcing a strict prohibition against writing custom replacements for commoditized storage, distributed query engines, or standard third-party connectors.

---

## 4. Missing-Input Verification Checklist & Conditional Decision Forks

### Open Decision Forks (Decision-Flipping Inputs Only)

| Fork ID | Unverified Input `[TBD / Verification Needed]` | Branch A Condition → Outcome Flip | Branch B Condition → Outcome Flip | Accountable Owner & Primary Verification Artifact |
|---|---|---|---|---|
| **Fork 1: Regulatory & Residency Gate** | Data classification, cross-border residency rules, and sovereign/air-gap cloud mandates `[TBD]` | Air-gapped or strict sovereign mandate bars commercial SaaS control planes → **Eliminates Full Buy; forces Build or Private-VPC Hybrid** | Standard VPC isolation, SOC2/ISO27001, and customer-managed keys suffice → **All three options remain viable** | **CISO & Legal** — Formal Data Residency & Cloud Control Compliance Sign-Off |
| **Fork 2: Time-to-Value Gate** | Binding production deadline for priority business/AI use cases and quarterly cost of delay `[TBD]` | Hard deadline `< [TBD]` months with material delay penalty exceeding Buy markup → **Eliminates Full Build; narrows to Buy vs. Commercial-First Hybrid** | Phased runway `≥ [TBD]` months tolerable without material revenue/compliance penalty → **Hybrid and Build remain viable** | **CTO Office & FP&A** — Executive Milestone Charter & Quantified Delay-Cost Model |
| **Fork 3: Engineering Bench Gate** | Current dedicated platform/data-infra FTE count, distributed-systems seniority, hiring lead time, and loaded FTE rate `[TBD]` | Dedicated bench `< [TBD]` FTEs with hiring freeze or slow recruiting runway → **Flips baseline from Hybrid to Guarded Managed Buy** | Mature bench `≥ [TBD]` senior infra FTEs available and sustainable → **Supports Hybrid Reuse (or Build if Fork 4 triggers)** | **CTO / VP Engineering & HR-Finance** — Engineering Capacity Audit & Loaded FTE Rate Card |
| **Fork 4: 3–5-Year TCO Crossover Gate** | Baseline & projected TB/PB storage, compute concurrency/spikiness, growth rate, and binding 5-year RFP quotes vs. cloud IaaS + FTE cost `[TBD]` | Low-to-moderate scale where 5-Yr Buy TCO undercuts Hybrid/Build by `> [TBD]%` after renewal risk adjustment → **Flips to Managed Buy** | Extreme steady-state scale where commercial markup exceeds fully loaded Build + SRE + migration cost by `> [TBD]%` → **Flips to Selective Build** *(Intermediate heterogeneous scale confirms **Hybrid Reuse**)* | **Enterprise Architecture, FinOps & Procurement VP** — Historical Telemetry + Normalized 5-Year RFP TCO Model |
| **Fork 5: Commercial & Asset Fitness Gate** | Vendor redline acceptance (price caps, open-table ownership, egress caps, exit SLAs) AND technical debt audit of reusable legacy assets `[TBD]` | Lead vendors reject renewal caps or open-table exit terms → **Disqualifies Full Buy; forces Hybrid Open-Seam or Build** | Legacy assets fail fitness audit with remediation cost `> [TBD]` → **Drops legacy reuse; shifts to Greenfield Commercial Core + Clean Control Plane** | **Procurement VP, Legal & Enterprise Architecture** — RFP Commercial Redline Matrix & Legacy Fitness Scorecard |

### Explicitly Deferred Details (Excluded from Executive Gate)
The following items do not flip the macro Build vs. Buy vs. Hybrid decision and are parked until post-gate implementation: granular BI dashboard ergonomics, long-tail secondary SaaS connector inventories, micro-level cloud region SKU tuning, and sprint-level migration wave sequencing.

---

## 5. Slide-by-Slide Page Blueprint (6 Main Slides + Structured Backup Group)

### Deck-Level Visual & Copy Governance Rules
- **Single Claim per Slide:** Every main slide advances exactly one decision argument; definitions, formulas, and raw scorecards reside exclusively in the `Backup` section (separated by a `backup-divider`).
- **Visual Variety & Zero-Fabrication Integrity:** Six distinct primary visuals across six main slides (zero adjacent repetition; maximum single visual share = 16.7%, strictly below 35%). Because quantitative enterprise inputs remain `[TBD / Verification Needed]`, main slides use structural/comparative analytical visuals rather than fabricated quantitative charts; the quantitative 5-year TCO crossover chart (`ui.ft_chart`) is explicitly locked in Backup B2 pending verified FP&A and RFP data.
- **Color, Focus & Spacing Restraint:** Structural monochrome palette (black/charcoal/mid-gray/light-gray/white: `#000000 / #333F48 / #505050 / #F2F2F2 / #FFFFFF`) occupies 85–90% of visual area; semantic accents stay within 10–15% (Accent Blue = recommended option / focal control seam; Risk Red = critical lock-in / cost of inaction), highlighting at most 1–2 focal elements per visual. Body text at 14pt, minimum annotation floor ≥9pt, vertical pill-to-body clearance ≥8px, title-to-pill clearance ≥12px, single-topology centered tightly below header rule with bottom-anchored source footer.
- **Copy Discipline:** Target ≤140–180 visible words per main slide (strictly below 200-word ceiling), zero first-person pronouns, zero audience direct address, zero component IDs or chart labels in headers/kickers, zero repeated facts within the same slide.

---

### Main Deck (Slides 1–6)

#### Slide 1 — Executive Comparison & Conditional Verdict
- **Header Style:** Executive Assertion Title + Scope Subtitle
  - **Main Title:** Hybrid Reuse Balances 3–5-Year TCO Control and Exit Leverage Pending Baseline Verification
  - **Subtitle:** Architectural & Commercial Comparison: Full Build vs. Managed Buy vs. Hybrid Reuse | Horizon: 3–5 Years `[TBD]`
- **Single Core Claim:** Neither pure Build nor pure Buy resolves both Year-1 velocity and Year-3+ commercial control; Hybrid Reuse is the conditional baseline winner across five orthogonal decision dimensions.
- **Primary Visual Recommendation:** **`ui.dimension_compare`** (3 parallel option columns × 5 strictly pure single-attribute rows: *3–5-Yr TCO Trajectory*, *Year-1 Time-to-Value*, *Architectural Portability*, *Engineering Burden*, *Renewal Leverage* — zero compound rows, zero header-echo rows).
  - *Focus Encoding:* Accent Blue on Hybrid column header pill and *Renewal Leverage* focal cell; Risk Red on Build *Engineering Burden* and Buy *Renewal Leverage* warning badges; remaining cells monochrome neutral.
- **Concise Visible-Copy Outline (~125 words):**
  - *Column Headers:* Full Build (Open-Source) | Full Buy (Managed SaaS) | Hybrid Reuse (Recommended Baseline)
  - *Core Matrix Cells (5 pure rows):*
    - **TCO Profile:** High fixed FTE floor; lower unit compute at extreme scale `[TBD]` | Low Year-1 entry; volatile variable spend & renewal risk `[TBD]` | Moderate baseline; bounded upside via portable compute `[TBD]`
    - **Time-to-Value:** Longest build & hardening runway `[TBD]` | Fastest turnkey launch `[TBD]` | Phased: fast commercial core, iterative control plane `[TBD]`
    - **Portability:** Full code & runtime autonomy | Proprietary storage & dialect lock-in | Open storage/catalog seam enables compute swaps
    - **Engineering Load:** Permanent 24/7 SRE, upgrades & patching | Minimal infra ops; vendor SLA-backed | Senior seam governance & FinOps; zero engine ops
    - **Renewal Leverage:** No vendor squeeze; cloud IaaS exposure | Weak post-entrenchment leverage | Strong leverage via credible engine substitution
  - *Footer Strip:* Status: Working hypothesis subject to 5 verification gates; no enterprise spend figures assumed.

---

#### Slide 2 — Architectural Ownership & The Hybrid "Double Tax" Boundary
- **Header Style:** Dual-Layer Header
  - **Main Title:** Platform Ownership & Exit-Seam Architecture
  - **Subtitle:** Hybrid Outperforms Only When Commercial Services Stay Commoditized and Custom Code Remains a Thin Open-Standard Seam
- **Single Core Claim:** Clear layer-by-layer ownership separates undifferentiated commercial engines from an internally controlled open-format governance seam, preventing Hybrid from collapsing into duplicate license and engineering costs.
- **Primary Visual Recommendation:** **`ui.architecture_frame`** (5 horizontal architectural layers stacked bottom-to-top: *1. Cloud Storage & Open Table Format → 2. Elastic Compute Engines → 3. Ingestion & Connectors → 4. Governance, Metadata & FinOps Control Plane → 5. Semantic & AI/BI Serving*, showing Buy vs. Build ownership bands and highlighting the open-standard decoupling boundary).
  - *Focus Encoding:* Accent Blue highlights Layer 1 (*Open Table/Storage Ownership*) and Layer 4 (*Thin Governance & FinOps Control Seam*) as the 2 decisive sovereignty nodes; Risk Red callout marks the **"Double Tax Boundary"** (prohibiting custom-built engines or un-audited legacy wrappers); Layers 2, 3, and 5 remain neutral gray commercial/domain zones.
- **Concise Visible-Copy Outline (~130 words):**
  - *Layer 5 (Serving — Domain Build / Commercial BI):* Business semantics, data products, and AI/ML interfaces owned internally.
  - *Layer 4 (Control Plane — Internal Own [Focal Blue]):* Unified catalog, RBAC/ABAC policy, lineage, and automated FinOps quotas.
  - *Layer 3 (Ingestion — Commercial Buy):* Managed CDC and standard SaaS connectors; custom ingestion restricted to proprietary sources.
  - *Layer 2 (Compute — Commercial Buy, Swappable):* Elastic SQL and distributed processing decoupled from data storage.
  - *Layer 1 (Storage & Format — Open Standard [Focal Blue]):* Customer-owned object storage in open table format eliminating proprietary data gravity.
  - *Boundary Rule Callout (Risk Red):* **Anti-"Double Tax" Gate:** Zero custom engine rebuilding; legacy assets failing technical fitness audit are retired, not wrapped.

---

#### Slide 3 — Full-Lifecycle TCO Anatomy & Hidden Cost Transfer
- **Header Style:** Dual-Layer Header
  - **Main Title:** Lifecycle TCO Drivers & Hidden Cost Exposure
  - **Subtitle:** Headline Year-1 Pricing Masks Structural 3–5-Year Cost Divergence Driven by Build Maintenance Toil and Buy Renewal Escalation
- **Single Core Claim:** Evaluating Build, Buy, and Hybrid on Year-1 license or IaaS rates distorts total economics; risk-adjusted TCO is governed by hidden downstream labor, consumption overrun, and switching costs.
- **Primary Visual Recommendation:** **`ui.bridge_gap`** (Primary focal visual, 65% canvas width: structural qualitative TCO anatomy bridging *Headline Year-1 Cost* → *4 Hidden Lifecycle Cost Drivers* [Loaded SRE/Maintenance Labor, Integration/Glue Debt, Consumption Overrun & Egress, Year-3+ Renewal & Migration Exit Tax] → *Risk-Adjusted 5-Year TCO Envelope* across the three options, strictly without fabricated dollar bars) paired asymmetrically with **`ui.kpi_strip`** (Auxiliary skeleton strip, 35% width: the 4 `[TBD]` baseline financial metrics required to unlock quantitative modeling in Backup B2).
  - *Focus Encoding:* Risk Red on *Build Maintenance/Opportunity-Cost Drag* and *Buy Consumption/Renewal Tax*; Accent Blue on *Hybrid Bounded Cost Corridor*; auxiliary KPI cards neutral gray with crisp `[TBD]` markers.
- **Concise Visible-Copy Outline (~135 words):**
  - *Focal Cost-Driver Bridge:*
    - **Headline Entry Cost:** Lowest apparent Year-1 cash outlay in Buy; highest upfront staffing commitment in Build.
    - **Hidden Build Drivers [Risk Red]:** Fully loaded SRE/on-call payroll, security patching, upgrade cycles, and delayed business value (`[TBD]` quarters).
    - **Hidden Buy Drivers [Risk Red]:** Uncapped consumption growth, cloud egress fees, proprietary re-engineering tax, and Year-3+ renewal hikes.
    - **Hybrid Control Corridor [Accent Blue]:** Caps variable spend via FinOps quotas and caps renewal premiums via open-table substitution—provided glue code stays bounded.
  - *Auxiliary Verification Strip (`[TBD]` Inputs Needed for Quantitative Model):* Current As-Is Spend `[TBD]` | Loaded Infra FTE Rate `[TBD]` | 5-Yr Compute Growth `[TBD]` | Normalized RFP Quotes `[TBD]`.

---

#### Slide 4 — Commercial Lock-In Neutralization & Procurement Guardrails
- **Header Style:** Executive Assertion Title + Scope Subtitle
  - **Main Title:** Open Technical Standards Require Binding Pre-Award Contract Guardrails to Deliver Real Exit Leverage
  - **Subtitle:** Commercial & Architectural Risk Posture: Unprotected SaaS Procurement vs. Decoupled Open-Seam Governance
- **Single Core Claim:** Technical openness (open table formats) fails to protect renewal economics unless Procurement simultaneously locks contractual price caps, egress limits, and exit SLAs prior to vendor award.
- **Primary Visual Recommendation:** **`ui.as_is_to_be`** (Side-by-side structured comparison contrasting *Unprotected Commercial Posture* vs. *Guarded Open-Seam Posture* across four commercial-technical seams, with an explicit bottom bar stating prerequisite conditions and fallback triggers).
  - *Focus Encoding:* Risk Red accent on left-side *Unprotected Renewal & Egress Exposure* node; Accent Blue on right-side *Pre-Award Contractual Exit Lock* node; supporting rows strictly monochrome.
- **Concise Visible-Copy Outline (~135 words):**
  - *Left Column — Unprotected Commercial Posture (Failure Mode):*
    - Proprietary storage and SQL dialects entrench workloads by Year 2.
    - Uncapped annual list-price escalation and punitive network egress charges block migration.
    - Consumption overages trigger mid-term true-ups without automated spend controls.
    - Ambiguous multi-vendor SLAs stall root-cause resolution during outages.
  - *Right Column — Guarded Open-Seam Posture (Target State):*
    - Customer-owned cloud storage in open table format paired with portable ANSI-SQL standards.
    - Pre-award RFP mandates: annual renewal price caps, egress waivers/caps, and `[TBD]`-day termination-assistance SLAs.
    - Committed-use discounting paired with FinOps circuit-breakers and workspace chargeback.
    - Explicit seam RACI separating vendor engine availability from internal governance SLAs.
  - *Precondition & Fallback:* Enforceable only **before** initial award; vendor refusal disqualifies Full Buy and triggers open-source fallback.

---

#### Slide 5 — Conditional Decision Forks & Threshold-Based Routing
- **Header Style:** Dual-Layer Header
  - **Main Title:** Conditional Decision-Flip Thresholds
  - **Subtitle:** Five Unverified Enterprise Thresholds Determine Whether Architecture Locks on Hybrid or Flips to Buy or Selective Build
- **Single Core Claim:** Rather than forcing an unverified verdict today, mutually exclusive threshold tracks define exact conditions under which the CTO and Procurement VP select Buy, Hybrid, or Build.
- **Primary Visual Recommendation:** **`ui.triage_flow`** (3 mutually exclusive IF/THEN decision tracks reading left-to-right: *Verified Trigger Conditions* → *Selected Strategy & Commercial Posture* → *Binding Approval Gate*, with auto-merged executive sign-off column on the right).
  - *Focus Encoding:* Accent Blue on Track 2 (*Hybrid Reuse — Baseline Path*); Risk Red highlight on hard veto triggers in Track 1 (*Capacity/Deadline Cliff*) and Track 3 (*Sovereignty/Air-Gap Mandate*); remaining nodes monochrome.
- **Concise Visible-Copy Outline (~140 words):**
  - **Track 1 — Flip to Guarded Managed Buy:**
    - *IF:* Dedicated platform bench `< [TBD]` FTEs, OR binding launch window `< [TBD]` months, OR 5-Yr Buy TCO beats Hybrid by `> [TBD]%` with signed exit caps.
    - *THEN:* Deploy commercial SaaS core under mandatory open-table and renewal-cap redlines; defer custom control-plane build.
  - **Track 2 — Confirm Hybrid Reuse [Baseline — Accent Blue]:**
    - *IF:* Standard VPC compliance suffices, bench meets `≥ [TBD]` senior architects, workload scale is moderate-to-high/spiky, and open-table PoC passes.
    - *THEN:* Procure commercial compute/connectors; own open storage, governance, and FinOps control plane; retire unfit legacy tools.
  - **Track 3 — Flip to Selective Open-Source Build:**
    - *IF:* Hard air-gap/sovereign mandate bars managed SaaS, OR extreme steady-state scale pushes commercial markup `> [TBD]%` above loaded Build + SRE TCO with mature infra bench.
    - *THEN:* Assemble self-managed open-source stack with dedicated SRE funding.
  - *Merged Gate:* Joint CTO & Procurement VP sign-off post-verification sprint.

---

#### Slide 6 — Tiered Executive Decision Ask & Verification Gate
- **Header Style:** Executive Assertion Title + Scope Subtitle
  - **Main Title:** Approve Conditional Hybrid Direction and Time-Boxed Verification Gate Before Multi-Year Commitments
  - **Subtitle:** Governance Decisions, Supporting Mandates & Cross-Functional Verification Plan | Target Sign-Off: `[TBD]`
- **Single Core Claim:** Approving a bounded verification and dual-track RFP sprint resolves all five decision-flipping unknowns before locking multi-year capital or engineering headcount.
- **Primary Visual Recommendation:** **`ui.decision_ask`** (Default `tiered` focal structure — strictly non-tabular to preserve priority hierarchy: Top **P0 Primary Decision Focal Card** with red-bordered *Impact of Non-Decision* box → Middle light-gray **P1 Parallel Authorization Cards** → Bottom lightweight **Cross-Functional Coordination Strip**).
  - *Focus Encoding:* Accent Blue left bar & badge on P0 Recommendation (*Approve Conditional Hybrid + Verification Gate*); Risk Red border on *Impact of Non-Decision*; P1 cards and coordination strip neutral monochrome.
- **Concise Visible-Copy Outline (~135 words):**
  - **P0 Primary Decision Required (Top Focal Card):**
    - *Decision:* Endorse Hybrid Reuse as conditional target architecture and launch `[TBD]`-week Pre-Commitment Verification & RFP Gate (Alternatives: Immediate Buy | Immediate Build).
    - *Owners & Deadline:* CTO & Procurement VP | Sign-Off by `[TBD]`.
    - *Impact of Non-Decision [Risk Red Box]:* Uncoordinated renewals lock in proprietary formats and fragmented spend; delayed RFP erodes negotiation leverage ahead of `[TBD]` expirations.
  - **P1 Parallel Authorizations (Middle Gray Cards):**
    - *1. Architecture PoC & Reuse Audit (CTO Office, `[TBD]`):* Execute legacy asset fitness audit and open-table portability test within `[TBD]` budget cap.
    - *2. Dual-Track Commercial RFP (Procurement VP, `[TBD]`):* Issue normalized 5-Yr TCO schedule (baseline + burst + exit) with mandatory price-cap and exit redlines.
  - **Cross-Functional Verification Strip (Bottom Bar):**
    - *FP&A / FinOps (`[TBD]`):* As-Is spend baseline, loaded FTE rates, 5-Yr sensitivity model | *CISO / Legal (`[TBD]`):* Residency mandate memo & exit SLA schedule.

---

### Backup Section (`section: "backup"`, Separated by `backup-divider`)
Non-essential reference material moved out of the 6-slide executive flow for Q&A traceability:
- **Backup B1 — Scope Glossary, Layer Boundaries & TCO Accounting Formula** (`ui.evidence_table`): Standardizes exact inclusion/exclusion rules (cloud IaaS, software licenses, egress, fully loaded FTEs including SRE/on-call, training, dual-run migration costs, and opportunity cost of delay) so Finance, Engineering, and Procurement operate on one accounting definition.
- **Backup B2 — Parameterized 5-Year Cumulative TCO Crossover & Sensitivity Model Shell** (`ui.ft_chart` — Locked `[TBD]` Template): Multi-series cumulative 5-year TCO line chart + stacked cost-driver breakdown showing breakeven crossover points across Build, Buy, and Hybrid; strictly blank/placeholder until FP&A and RFP figures are verified, preventing fabricated quantitative visuals.
- **Backup B3 — Mandatory Procurement RFP Commercial & Exit Clause Checklist** (`ui.evidence_table`): Verifiable negotiation scorecard covering open-table storage ownership, annual renewal-escalation ceiling (`[TBD]%`), egress-fee waivers/caps, burst overage notification thresholds, SLA credit schedules, and termination-assistance transition window (`[TBD]` days).
