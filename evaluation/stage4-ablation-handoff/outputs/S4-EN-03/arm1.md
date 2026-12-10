# Executive Report Plan: ERP Cutover Readiness Review, Critical-Path Vendor Blocker Escalation, and Revised Go-Live Baseline

| Governance Attribute | Specification |
| :--- | :--- |
| **Target Audience** | Steering Committee |
| **Communication Goal** | Executive Escalation & Go-Live Baseline Decision |
| **Decision Mandate Scale** | Program-wide ERP cutover go-live baseline, formal vendor escalation remedies, and contingency resource authorization (excluding Phase 2 functional enhancements and unrelated BAU IT work) |
| **Core Decision Question** | Should the program re-baseline ERP go-live with formal contractual remedies, hold the original date under a hard-gated recovery sprint, or execute a phased cutover decoupling the blocked vendor component? |
| **Go/No-Go Veto Threshold** | Zero open Severity-1/Severity-2 critical-path blockers; verified full mock cutover and financial reconciliation within the business blackout window `[TBD / Verification Needed]`; signed rollback readiness |
| **Current Evidence State** | **Conditional / Evidence-Pending Readiness** — Empirical schedule, defect, cost, and contract records remain `[TBD / Verification Needed]`; final option selection is locked to pre-meeting verification forks (Section 4) |

---

## 1. Executive Conclusion, Decision Ask & Next-Step Arrangement

### 1.1 Executive Judgment (Claim — Evidence — Debate — Convergence)

- **Core Claim**: Unconditional commitment to the original ERP go-live date `[TBD / Verification Needed]` is operationally untenable while a critical-path vendor blocker remains unresolved and unverified through full regression and mock cutover. Steering Committee intervention is required immediately to elevate vendor accountability to the executive/contractual level and lock a conditional baseline rule before the cutover freeze gate `[TBD / Verification Needed]`.
- **Verified Fact vs. Evidence Gap**: The escalation mandate establishes an active critical-path vendor blocker threatening ERP cutover readiness and necessitating a baseline review. Exact schedule float remaining (`B_rem`), verified vendor remediation lead time (`L_rem`), mock-cutover pass rates, weekly delay burn (`r_burn`), and contractual liquidated-damage terms remain `[TBD / Verification Needed]`. No fabricated schedule slip or cost estimate is substituted for primary records.
- **Core Tradeoff & Rebuttal**: Holding an infeasible cutover date does not maintain vendor accountability; it compresses mandatory testing and reconciliation, converting a manageable schedule variance into a high-severity post-go-live financial and operational outage. Conversely, granting an unconditional baseline extension without contractual reservation of rights forfeits commercial recourse and risks open-ended burn accumulation. Discipline requires pairing a **verified, date-gated baseline decision** with **formal executive and contractual vendor remedies**.
- **Conditional Convergence**: Until the four high-leverage verification items (Section 4.1) close ahead of the Steering Committee session, the program adopts a **Conditional Decision Framework**:
  - **If verified vendor remediation plus re-test exceeds remaining critical-path float (`L_rem > B_rem`) and the blocker is core-coupled**: Execute **Option A (Controlled Re-Baseline)** paired with a formal vendor cure notice.
  - **If `L_rem ≤ B_rem` with verifiable recovery milestones and zero skipped reconciliation gates**: Execute **Option B (Time-Boxed Recovery Sprint)** governed by an automatic Go/No-Go circuit breaker at `[T-minus TBD days]`.
  - **If the blocked vendor deliverable is architecturally separable from core ledger/order-to-cash integrity and passes Finance/Audit control sign-off**: Evaluate **Option C (Phased/Scoped Cutover)** only if net economic and operational risk beats Option A.

### 1.2 Tiered Decision Ask (Non-Egalitarian Focus Hierarchy)

All Steering Committee requests are strictly tiered by urgency and impact, carrying all four mandatory decision elements (**Matter & Recommendation — Consequence of Deferral — Accountable Owner — Hard Deadline**).

#### P0 — Primary Decision (Mandatory Gate)
- **Matter & Options**: Approve the **Conditional Go-Live Baseline Rule** and select the active execution path upon receipt of Verification Items V1–V4:
  - **Option A — Controlled Re-Baseline (Default Recommended Path if `L_rem > B_rem` and core-coupled)**: Shift go-live to the next verified business window `[TBD / Verification Needed]`, preserve full mock-cutover exit criteria, and issue formal contractual cure notice.
  - **Option B — Time-Boxed Recovery Sprint (Conditional Only if `L_rem ≤ B_rem`)**: Hold baseline `[TBD / Verification Needed]` under a `[TBD-day]` daily-gated sprint with pre-authorized automatic trigger to Option A if any interim gate slips.
  - **Option C — Phased/Scoped Cutover (Conditional Only if Core-Decouplable)**: Go live on baseline `[TBD / Verification Needed]` excluding the blocked vendor component, activating verified manual/interim controls and a contracted Wave-2 delivery schedule.
- **Consequence of Deferral**: Uncontrolled continuation past the cutover freeze date `[TBD / Verification Needed]` forces ad-hoc testing shortcuts, collides with financial close blackout periods, locks in unbudgeted team burn `[TBD / week]`, and exposes core enterprise operations to a failed cutover or emergency rollback.
- **Accountable Owner**: Steering Committee Chair & Executive Program Sponsor.
- **Hard Deadline**: `[TBD / Verification Needed — Must precede Cutover Freeze Gate by ≥5 working days]`.

#### P1 — Enabling Authorizations (Supporting Controls)
1. **Executive Vendor Escalation & Contractual Reservation of Rights**
   - **Action**: Authorize CIO, Procurement Lead, and Legal Counsel to initiate executive-to-executive escalation with vendor C-suite, issue formal written notice preserving all SLA/liquidated-damage rights (preventing implied waiver upon any baseline shift), and demand a committed senior vendor engineering recovery squad at zero incremental fee.
   - **Consequence of Deferral**: Blocker remains queued at working-level vendor support; granting a schedule extension informally waives contractual claim remedies.
   - **Accountable Owner**: CIO, Head of Procurement, General Counsel.
   - **Hard Deadline**: `[TBD / Verification Needed — Within 48 hours of Steering Committee approval]`.
2. **Contingency Burn & Resource Continuity Authorization**
   - **Action**: Pre-authorize conditional funding envelope `[TBD / Verification Needed]` covering either Option A extended SI/internal burn (`ΔT × r_burn`) or Option C interim manual-control staffing, released strictly upon Fork F1/F3 verification.
   - **Consequence of Deferral**: Critical system-integrator (SI) specialists and business SMEs roll off prior to the revised cutover window, multiplying rework and rehiring delays.
   - **Accountable Owner**: CFO & ERP Program Director.
   - **Hard Deadline**: `[TBD / Verification Needed — Aligned with P0 Baseline Decision]`.

#### P2 — Cross-Functional Coordination & Alignment
- **Action**: Lock the next available non-blackout financial/operational cutover window, align external customer/supplier cutover communications, and schedule external/internal audit sign-off for revised mock cutover `[TBD / Verification Needed]`.
- **Accountable Owner**: Business Process Owners (Finance, Supply Chain, Commercial), Cutover Manager, Internal Audit Lead.
- **Target Completion**: `[TBD / Verification Needed — Within 5 working days post-P0]`.

### 1.3 Next-Step Arrangement

| Phase | Concrete Deliverable | Accountable Owner | Target Timing | Exit Verification |
| :--- | :--- | :--- | :--- | :--- |
| **1. Pre-Decision Verification Sprint** | Close Verification Items V1–V4 (raw vendor root-cause & lead time, architectural coupling assessment, blackout calendar slots, MSA remedy & burn model) | ERP Program Director, Enterprise Architect, Procurement/Legal, Finance Lead | `[TBD — Complete ≥48 hrs before Steering Committee]` | Signed primary evidence artifacts attached; Conditional Forks F1–F4 resolved to binary branches |
| **2. Steering Committee Decision Lock** | Ratify P0 Baseline Option (A, B, or C) and P1 Vendor Remedy & Contingency Authorizations | Steering Committee Chair / CFO / CIO | `[TBD — Steering Committee Session]` | Formal decision minutes signed; Reservation of Rights notice approved |
| **3. Execution & Circuit-Breaker Governance** | Dispatch vendor executive notice; execute revised cutover runbook or daily-gated recovery sprint; enforce automated Go/No-Go gate | Cutover Manager, Vendor Executive Sponsor, Business Leads | `[TBD — Immediate post-approval through Cutover Window]` | Zero Sev-1/2 blockers; Mock Cutover & Reconciliation signed on verbatim Go/No-Go form |

---

## 2. Analytical Framework, Principal Contradiction, Tradeoff Analysis & Evidence Structure

### 2.1 Grounding in Operational Reality

Surface-level remedies—such as instructing the vendor to add weekend hours or arbitrarily shifting go-live by an unvalidated buffer—mask the physical mechanics of ERP cutover. Cutover readiness is governed by a strict serial chain of mandatory operational handoffs:

1. **Vendor Blocker Remediation** (root-cause isolation, code/configuration patch, vendor unit verification);
2. **End-to-End Integration & Regression Testing** (verifying patch stability across upstream/downstream interfaces without introducing new Sev-1 defects);
3. **Full Mock Cutover & Data Reconciliation** (executing extraction, transformation, load, and penny-accurate trial-balance/sub-ledger reconciliation inside the permitted business blackout window);
4. **Operational & Audit Readiness Sign-Off** (business SOP alignment, hypercare staffing lock, rollback drill verification).

When the vendor blocker stalls Step 1, downstream steps cannot simply run in parallel without breaking data integrity. Any compression of Steps 2–4 shifts failure risk from a pre-cutover schedule slip into a live operational outage.

### 2.2 Principal Contradiction Working Hypothesis & Competing Explanations

> **Epistemic Status**: **Working Hypothesis (Pending Primary Evidence Verification)**. The framing below structures diagnosis and prevents unfocused questioning; it is subject to immediate revision once primary artifacts V1–V4 are inspected.

- **Candidate Principal Contradiction**: **Rigid original go-live date and fixed business blackout windows versus unverified critical-path vendor remediation capacity and non-negotiable cutover exit gates.**
- **Why This Contradiction Governs Secondary Symptoms**: Internal UAT rework, business SME fatigue, rising SI burn, and stalled cutover dress rehearsals are downstream effects of holding a fixed target date while the upstream critical-path dependency remains unclosed. Resolving secondary workstream friction cannot unblock go-live until this primary contradiction is resolved.

#### Competing Explanations & Decision-Flip Map

| Competing Explanation | Core Causal Mechanism | Decisive Falsification Observation | Resulting Decision Flip |
| :--- | :--- | :--- | :--- |
| **H1: Structural Vendor Delivery & Capacity Deficit** | Vendor blocker reflects deep architectural/code defects or severe vendor engineering under-resourcing; realistic fix + regression + mock cutover (`L_rem`) structurally exceeds remaining float (`B_rem`). | Raw vendor defect root-cause log and independent technical review show `L_rem > B_rem` with serial dependencies that cannot be parallelized. | **Forces Option A (Controlled Re-Baseline)** + formal contractual cure notice (or Option C only if H3 holds). Eliminates Option B. |
| **H2: Cross-Party Governance Friction & Recoverable Bottleneck** | Blocker is technically bounded (`L_rem ≤ B_rem`) but stalled by vendor working-level deprioritization, unclear interface specifications, or slow client-side sign-offs. | Independent engineering audit confirms deterministic patch ETA inside `B_rem`, and client/vendor joint blockers clear immediately upon C-suite intervention. | **Enables Option B (Time-Boxed Recovery Sprint)** holding baseline under a hard-gated circuit breaker; avoids unnecessary blackout-window jump. |
| **H3: Scope & Architecture Over-Coupling** | Vendor blocker is real and non-recoverable inside baseline float, but resides in a separable edge integration, report, or non-core module rather than the core financial/O2C spine. | Enterprise Architecture dependency trace and Finance/Audit control review certify core ledger/transaction integrity under a bounded manual/interim workaround. | **Unlocks Option C (Phased/Scoped Cutover)** preserving original baseline for core ERP while shifting blocked vendor scope to contracted Wave 2. |

### 2.3 Epistemic Dependency Map

The diagram below models **analytical decision dependencies**—showing how each upstream verification answer alters downstream baseline premises—distinct from chronological project tasks.

```mermaid
flowchart TD
  V1["V1: Verified Vendor Root Cause & End-to-End Remediation Lead Time (L_rem vs. B_rem)"]
  V2["V2: Architectural Coupling & Interim Control Auditability (Core Spine vs. Separable Scope)"]
  V3["V3: Next Non-Blackout Business Window (Incremental Slip vs. Discrete Quarter Jump)"]
  V4["V4: Contractual SLA Remedies & Net Economic Delta (C_slip vs. C_alt)"]
  D1["Gate 1: Is Full-Scope Original Baseline Feasible? (L_rem <= B_rem)"]
  D2["Gate 2: Is Phased/Scoped Cutover Structurally & Auditably Viable?"]
  D3["Gate 3: Economic & Risk Optimization Across Feasible Options"]
  OUT_B["Option B: Time-Boxed Recovery Sprint + Hard Circuit Breaker"]
  OUT_C["Option C: Phased Cutover + Contracted Wave-2 Remediation"]
  OUT_A["Option A: Controlled Re-Baseline + Formal Cure Notice & Reservation of Rights"]

  V1 --> D1
  D1 -- "Yes (H2 Confirmed)" --> OUT_B
  D1 -- "No (H1 Confirmed)" --> D2
  V2 --> D2
  D2 -- "No (Core-Coupled)" --> OUT_A
  D2 -- "Yes (H3 Confirmed)" --> D3
  V3 --> D3
  V4 --> D3
  V3 --> OUT_A
  V4 --> OUT_A
  D3 -- "Option C Net Risk & Cost Superior" --> OUT_C
  D3 -- "Option A Net Risk & Cost Superior" --> OUT_A
```

### 2.4 Strategic Tradeoff Analysis: As-Is Baseline vs. Intervention Assumptions vs. To-Be Scenarios

To preserve strict analytical boundaries, **As-Is Baseline facts**, **Intervention Assumptions**, and **To-Be Projected Outcomes** are segregated below. All five comparison dimensions are strictly orthogonal (single attribute per row, no merged compound dimensions).

- **As-Is Baseline (Current Unmitigated Trajectory)**: Original target go-live `[TBD Date]`, active critical-path vendor blocker unresolved, mock cutover / full reconciliation incomplete `[TBD Status]`, project-level escalation exhausted without binding vendor fix date. Continuing As-Is without intervention leads to an unvalidated cutover attempt or last-minute emergency abort.
- **Intervention Assumptions**: (1) Executive escalation triggers senior vendor technical allocation within `[TBD hours]`; (2) Mandatory Go/No-Go reconciliation and rollback criteria remain non-negotiable across all options; (3) Contractual Reservation of Rights accompanies any baseline adjustment.

| Pure Comparison Dimension | Option A: Controlled Re-Baseline | Option B: Time-Boxed Recovery Sprint | Option C: Phased / Scoped Cutover |
| :--- | :--- | :--- | :--- |
| **1. Schedule Certainty** | **High** (contingent on locking next verified window `[TBD Date]` and verified `L_rem` plus buffer) | **Low to Moderate** (viable strictly if `L_rem ≤ B_rem`; zero tolerance for secondary regression defects) | **Moderate to High** for core scope on `[TBD Baseline]`; Wave-2 vendor scope shifts to `[TBD Date]` |
| **2. Cutover Operational Risk** | **Lowest** — Preserves full regression, full mock cutover, data reconciliation, and rollback drill | **Highest** — Compressed testing cycle heightens regression escape and blackout-window overrun exposure | **Moderate** — Protects core ERP stability only if interim manual controls pass audit verification; introduces dual-process friction |
| **3. Net Financial Delta (`ΔC`)** | Incremental burn `r_burn × ΔT` + business delay cost minus recoverable vendor SLA credits `[TBD / Verification Needed]` | Lowest direct cash burn if successful `[TBD]`; highest tail loss if sprint fails late and triggers emergency abort | Avoids full-program delay burn `[TBD]`; adds interim manual-ops staffing + Wave-2 integration/cutover cost `[TBD]` |
| **4. Contractual Enforcement Position** | **Strong** if paired with formal Cure Notice and explicit Reservation of Rights prior to signing baseline change | **Moderate** — Retains original deadline as contractual yardstick, but weakens claim if internal sign-offs also slipped | **Mixed** — Requires formal SOW milestone split and partial-acceptance carve-out to avoid waiving vendor breach |
| **5. Business Calendar Fit** | Dependent on Fork F3: clean if incremental slot exists; disruptive if blackout forces multi-month jump `[TBD]` | Preserves originally scheduled financial/commercial cutover window if successful | Preserves core financial cutover window; creates temporary operational manual burden for affected business unit `[TBD]` |

### 2.5 Evidence Governance, Four-State Inventory & Quantitative Verification Rules

#### Four-State Evidence Classification

| Evidence Category | Assigned Status | Current Scope & Analytical Impact |
| :--- | :--- | :--- |
| Escalation mandate, Steering Committee audience, critical-path vendor blocker context, need for baseline review | **Supplied** | Establishes decision framing and governance scope; does not supply empirical schedule, defect, cost, or contract figures. |
| Critical-path master schedule & float ledger; raw vendor defect tracker & signed ETA; Mock Cutover runbook timings & reconciliation logs; MSA/SOW SLA & liquidated-damages clauses; weekly burn-rate & business blackout calendar | **Unavailable** | Directly blocks final selection among Options A, B, and C, exact revised go-live date calculation, and quantified net financial delta (`ΔC`). Resolved via Section 4.2 checklist before final decision. |
| Raw daily stand-up notes, Sev-3/Sev-4 cosmetic ticket backlog, granular unit-test logs, individual training rosters | **Omitted** | Intentionally excluded from Steering Committee main deck to preserve decision density; maintained in working-level program repositories and available on audit request. |
| Post-go-live Phase 2 functional roadmap, unrelated BAU IT projects, long-term vendor strategic renewal beyond current cutover remedies | **Out-of-Scope** | Formally outside this Steering Committee escalation mandate. Essential cutover evidence is never reclassified as out-of-scope to obscure gaps. |

> **Raw Record vs. Derived Summary Rule**: Verbal vendor assurances, manual RAG status slides, and high-level percentage-complete summaries are classified as **derived narratives** and cannot substitute for **raw operational records** (system defect exports, executed mock-cutover timestamps, signed reconciliation balances, executed contract clauses).

#### Quantitative Verification & Threshold Direction Governance

Once raw inputs V1–V4 are retrieved, all derived metrics presented to the Steering Committee must satisfy the following calculation and logic rules:

1. **Explicit Denominators & Metric Types**:
   - **Readiness Completion (%)**: Strictly defined as *(Mandatory Go/No-Go Exit Criteria Verified Passed) / (Total Mandatory Go/No-Go Exit Criteria)*—never raw task count, which allows trivial administrative tasks to mask an unclosed Sev-1 blocker.
   - **Schedule Variance (`ΔT`)**: Signed difference `ΔT = T_revised - T_baseline` (`+` = slip, `-` = acceleration), stating calendar days versus working days explicitly, with all relative countdowns (`T-minus X days`) anchored to an explicit absolute freeze date.
   - **Effort vs. Duration Boundary**: Distinguish headcount, FTE, person-days, and elapsed calendar duration. Adding vendor person-days cannot be assumed to compress serial critical-path testing or data-load tasks linearly.
   - **Rounding-Level Control (Cutover Runbook)**: Sum exact unrounded step durations before rounding total downtime to hours/minutes; step-by-step rounding distorts blackout-window feasibility.
   - **Signed Financial Delta (`ΔC`)**: Retain signed direction `ΔC = C_option_X - C_option_Y` and segregate direct cash burn (`r_burn × ΔT`), internal opportunity cost, recoverable SLA penalties (`R_sla`), and unquantified outage risk. Lower direct cash spend never equates to lower total enterprise risk.
2. **Algebraic Feasibility Conditions (Necessary vs. Sufficient Distinction)**:
   - **Cutover Blackout Feasibility (Necessary, Not Sufficient)**:
     - Let $T_{\text{cut}} = \sum_{i=1}^{n} t_i + t_{\text{recon}} + t_{\text{contingency}}$, rollback duration = $T_{\text{rollback}}$, decision cut-off = $T_{\text{pnr}}$, and maximum business blackout ceiling = $W_{\text{max}}$.
     - **Necessary condition** for safe execution: $T_{\text{cut}} \le W_{\text{max}}$ **and** $T_{\text{pnr}} + T_{\text{rollback}} \le W_{\text{max}}$. Meeting timing alone is **not sufficient** without zero open Sev-1/Sev-2 blockers and signed reconciliation.
   - **Full-Scope Baseline Infeasibility (Sufficient Condition for Re-Baseline or De-Coupling)**:
     - Let end-to-end remediation duration $L_{\text{rem}} = t_{\text{fix}} + t_{\text{sit}} + t_{\text{reg}} + t_{\text{mock}}$ (net of empirically verified parallel overlap) and remaining critical-path buffer = $B_{\text{rem}}$.
     - If $L_{\text{rem}} > B_{\text{rem}}$ with zero verified parallel compression, full-scope go-live on the original baseline is **infeasible**.
   - **Economic Comparison Threshold**:
     - Controlled slip net direct cost: $C_{\text{slip}}(\Delta T) = (r_{\text{burn}} \cdot \Delta T) + C_{\text{biz\_delay}} - R_{\text{sla\_credit}}$.
     - Alternative path direct cost: $C_{\text{alt}} = C_{\text{accel/workaround}} + C_{\text{wave2}}$.
     - Decision rule compares signed $\Delta C = C_{\text{alt}} - C_{\text{slip}}(\Delta T)$ **jointly** with operational tail-risk tolerance—never via direct cost alone.
3. **Bounded Conclusions Enforcement**:

| Verification State at Delivery | Permissible Steering Committee Claim | Prohibited Overclaim |
| :--- | :--- | :--- |
| Recalculated on raw records with matching definitions | "Verified consistent under stated formula and baseline scope" | Claiming real-world cutover success is guaranteed |
| Confirmed discrepancy in vendor ETA or runbook math | Identify exact input/step delta and schedule impact | Treating proposed fix as completed remediation |
| Key input or definition remains `[TBD]` | State judgment is conditional on stated open fork | Presenting an unverified guess as fact or assuming pass |
| Estimate, budget, or simulation only | Label explicitly as projection / working estimate | Presenting simulation timings as measured mock-cutover proof |

---

## 3. Key Risks, Dissenting Views / Counter-Arguments & Boundary Conditions

### 3.1 Targeted Rebuttal of Anticipated Steering Committee Objections

| Anticipated Objection | Direct Analytical Rebuttal | Explicit Concession & Boundary Condition |
| :--- | :--- | :--- |
| **1. "Holding the original go-live date keeps pressure on the vendor; re-baselining rewards vendor failure."** | Retaining a mathematically infeasible target (`L_rem > B_rem`) transfers pressure onto internal testing and reconciliation gates, not onto vendor code quality. Vendor accountability is enforced via contractual cure notices, milestone payment holdbacks, and liquidated damages—not an artificial calendar date that threatens core operations. | **Concession**: If V1 verifies `L_rem ≤ B_rem` with deterministic fix proof, Option B preserves date pressure cleanly via a hard-gated recovery sprint. |
| **2. "Deploying a manual workaround or partial scope avoids any go-live delay."** | Workarounds only eliminate schedule impact when the blocked deliverable sits outside the core financial/transactional spine. Manual bridging across core ledger, inventory, or billing flows creates compounding reconciliation errors and audit qualification risk after go-live. | **Concession**: If V2 confirms architectural separability AND Finance/Audit formally signs off interim manual control capacity, Option C becomes a viable candidate subject to net cost/risk review. |
| **3. "Formal contractual escalation to vendor C-suite will sour collaboration and slow engineering fixes."** | Working-level escalation has already failed to clear the critical-path blocker within existing float. Dual-track governance separates commercial/legal notice (preserving rights and elevating executive staffing priority) from collaborative joint engineering triage—preventing silent default without halting technical work. | **Concession**: If V4 reveals material client-side co-causation (e.g., late client spec sign-offs), formal notice shifts from unilateral penalty assertion to a binding Joint Recovery Charter with shared accountability gates. |
| **4. "Re-baselining breaches the program budget ceiling."** | Comparing controlled slip burn (`C_slip(ΔT)`) against an assumed zero-cost original baseline commits a false-baseline error: an unready cutover carries asymmetric tail costs (emergency rollback, order/billing halt, statutory close failure, extended emergency hypercare) far exceeding planned extension burn. | **Concession**: If V3 shows a blackout calendar forces a multi-quarter slip (`ΔT` large), Option A burn may exceed tolerance, elevating the urgency of validating Option B or Option C. |

### 3.2 Critical Program & Commercial Risks

1. **Blackout Calendar Quantization Risk**: Financial month-end/quarter-end freezes or peak commercial seasons may prevent a linear 2–3 week slip, forcing a discrete multi-month shift in go-live. *Mitigation*: Verify exact non-blackout slots (V3) prior to announcing any revised target date.
2. **Implied Contractual Waiver Risk**: Granting a baseline extension informally via steering minutes or emails without an explicit Reservation of Rights can waive SLA penalties and delay-claim entitlements. *Mitigation*: Legal Counsel must issue formal written Reservation of Rights concurrently with any baseline revision.
3. **Hotfix Regression Cascade**: Rushed vendor patches bypassing full regression and mock cutover frequently introduce silent downstream reconciliation failures. *Mitigation*: Lock mandatory exit criteria as non-negotiable across all options; no executive override of mock-cutover reconciliation sign-off.
4. **SI & Business SME Attrition Risk**: Unfunded timeline extensions trigger key SI consultant roll-offs and business team fatigue. *Mitigation*: P1 pre-authorizes retention/continuity budget immediately upon P0 baseline lock, and pauses non-critical cutover workstreams during vendor remediation to conserve SME capacity.

### 3.3 Boundary Conditions & Plan Invalidation Triggers

- **Scope Boundary**: This escalation plan governs only the current ERP cutover release and its critical-path vendor blocker; downstream Phase 2 enhancements are deferred until hypercare exit criteria clear.
- **Automatic Re-Evaluation Triggers**: Any of the following events immediately invalidates the active option and forces an emergency Steering Committee reconvening within 24 hours:
  1. Emergence of a second critical-path Sev-1 blocker during regression or mock cutover;
  2. Vendor failure to mobilize named senior engineering leads or deliver the verified patch within `[TBD hours]` of formal notice;
  3. Mock cutover execution time exceeding `W_max - T_rollback`, eliminating safe rollback capacity;
  4. Audit or Finance withdrawal of sign-off on interim manual controls (under Option C).

---

## 4. Missing-Input Verification Checklist & Conditional Forks

### 4.1 High-Leverage Conditional Forks (Open Forks)

Non-flipping operational details are pruned out of executive review. Only the four forks below materially flip the Steering Committee's baseline or escalation decision.

#### Open Fork F1 — Vendor Remediation Lead Time vs. Remaining Critical-Path Float (`L_rem` vs. `B_rem`)
- **Decision-Flip Question**: Does verified end-to-end vendor remediation (patch + SIT + full regression + mock cutover rehearsal) exceed remaining critical-path float before the cutover freeze date?
- **Branch F1-A (`L_rem > B_rem` or root cause unconfirmed)**: Full-scope original baseline is infeasible → **Prunes Option B**; forces **Option A (Controlled Re-Baseline)** or **Option C** (only if F2-B holds).
- **Branch F1-B (`L_rem ≤ B_rem` with deterministic fix plan & verified test window)**: Full-scope recovery remains feasible → **Activates Option B (Time-Boxed Recovery Sprint)** with automatic circuit breaker reverting to Option A upon any milestone miss.

#### Open Fork F2 — Architectural Separability & Auditable Interim Controls
- **Decision-Flip Question**: Can the blocked vendor component be decoupled from the core ERP transactional/financial spine without breaking statutory reconciliation, backed by signed Finance/Audit interim manual controls?
- **Branch F2-A (Core-coupled or unaudited manual gap)**: Phased cutover creates unacceptable post-go-live outage/audit risk → **Prunes Option C**; narrows decision strictly to Option A vs. Option B.
- **Branch F2-B (Cleanly separable & audit-approved manual control)**: Phased cutover is structurally viable → **Retains Option C** for economic/risk comparison against Option A via F3 and F4.

#### Open Fork F3 — Business Blackout Calendar & Revised Window Granularity (`ΔT`)
- **Decision-Flip Question**: What is the earliest viable non-blackout cutover window after `[TBD Baseline]`, and does skipping the original date cause an incremental slip or a discrete multi-month jump?
- **Branch F3-A (Incremental window, e.g., ≤1 financial cycle)**: Moderates `C_slip(ΔT)` and attrition risk → **Strongly favors Option A** for clean full-scope cutover.
- **Branch F3-B (Discrete multi-month jump due to peak season / fiscal close)**: Sharply amplifies `C_slip(ΔT)` and SME retention cost → **Raises threshold value of Option B recovery sprint or Option C phased cutover**.

#### Open Fork F4 — Contractual Remedy Strength & Co-Causation Allocation
- **Decision-Flip Question**: Do executed MSA/SOW clauses provide enforceable cure periods, payment holdbacks, or liquidated damages—and are all client-side upstream dependencies verified closed?
- **Branch F4-A (Unambiguous vendor breach + enforceable remedies)**: Supports formal **Cure Notice, Milestone Holdback, and Reservation of Rights** offsetting `C_slip(ΔT)`.
- **Branch F4-B (Ambiguous SLA terms or documented client-side dependency delays)**: Unilateral penalty demand risks commercial deadlock → **Shifts P1 escalation to a binding Executive Joint Recovery Charter** capping incremental vendor change orders.

### 4.2 Minimal Pre-Meeting Verification Checklist

| ID | Linked Fork | Exact Primary Record Required (Raw Artifact) | Accountable Custodian | Verification Deadline | Current Status | Decision-Flip Threshold |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **V1** | F1 | Raw defect tracker export + vendor signed engineering root-cause & fix plan + independent SI/internal estimate of `L_rem` vs. master schedule float `B_rem` | ERP Program Director & Technical Lead | `[TBD — ≥48 hrs pre-SteerCo]` | `Unavailable` | `L_rem > B_rem` eliminates Option B |
| **V2** | F2 | Enterprise Architecture interface dependency map + written Finance/Internal Audit determination on manual workaround feasibility & SOX/statutory control impact | Enterprise Architect, Finance Controller, Internal Audit | `[TBD — ≥48 hrs pre-SteerCo]` | `Unavailable` | Any core ledger/O2C coupling or audit veto eliminates Option C |
| **V3** | F3 | Official corporate financial-close & commercial blackout calendar + latest mock-cutover elapsed duration (`T_cut`) & rollback duration (`T_rollback`) log | Cutover Manager & Business Operations Lead | `[TBD — ≥48 hrs pre-SteerCo]` | `Unavailable` | Blackout jump duration (`ΔT`) & `T_cut + T_rollback` vs. `W_max` |
| **V4** | F4 | Executed vendor MSA/SOW SLA, acceptance, cure & LD clauses + Finance-verified weekly program burn model (`r_burn`) & workaround cost sheet (`C_alt`) | Procurement Lead, Legal Counsel, Finance Business Partner | `[TBD — ≥48 hrs pre-SteerCo]` | `Unavailable` | Presence of enforceable remedies + signed net delta `ΔC = C_alt - C_slip` |

### 4.3 Deferred Working-Level Details (Excluded from Executive Main Deck)

To prevent executive overload and keep the Steering Committee focused on decision-flipping forks, the following items are explicitly held at the working-team level (or Backup only):
- Granular Sev-3/Sev-4 cosmetic or low-priority ticket queues not on the cutover critical path;
- End-user training completion breakdowns by sub-department (unless breaching a mandatory Go/No-Go gate);
- Historical daily stand-up action logs and resolved non-vendor integration issues;
- Detailed technical code-level debugging traces beyond root-cause category and lead-time proof.

---

## 5. Slide-by-Slide Page Blueprint (6 Main Slides + Backup Appendix Group)

### Deck Architecture & Visual Governance Specifications

- **Deck Structure**: **6 High-Density Main Slides** carrying the complete escalation argument and decision chain, followed by a dedicated **Backup Appendix Group** (separated by a backup divider) for raw verification ledgers, calculation tables, and verbatim sign-off forms.
- **Single-Claim & Copy-Budget Discipline**: Exactly one core claim per slide; visible slide text strictly ≤130 English words (concise, scannable executive prose; each fact stated once; zero first-person pronouns or audience-directed phrasing; zero component IDs or chart names inside headers).
- **Primary Visual Diversity**: 6 completely distinct primary visuals across the 6 Main Slides (0 consecutive repeats; maximum single visual share = 16.7%, strictly below the 35% cap).
- **Color Restraint & Focus Hierarchy**: Monochrome structural base (Black `#000000`, Slate `#333F48`, Muted Gray `#505050`, Light Fill `#F2F2F2`, White `#FFFFFF`); semantic accents restricted to ≤15% of visual area (**Accent Blue `#0077C8`** = recommended path / primary decision gate; **Risk Red** = critical-path blocker / deferral consequence). Only 1–2 decisive nodes highlighted per diagram.
- **Layout & Readability Floor**: Single primary visual top-aligned (~16px beneath header divider) and horizontally centered with bottom-anchored source footer; body copy 14pt, minimum label size ≥9pt; vertical clearance between status pills and body text ≥8px; horizontal clearance between titles and pills ≥12px; strict 2D axis orthogonality on all matrices and swimlanes.

---

### Main Deck Blueprint (Slides 1–6)

#### Slide 1 — Executive Escalation & Cutover Readiness Verdict
- **Core Question Answered**: Is the ERP program ready to commit unconditionally to the original go-live baseline?
- **Header Style**: Claim-led executive title + scope/readiness subtitle.
  - **Title**: *Unresolved Critical-Path Vendor Blocker Precludes Unconditional Go-Live Commitment*
  - **Subtitle**: *ERP Cutover Readiness Gate Assessment | Baseline Target: `[TBD]` | Evidence Status: Pre-Freeze Escalation*
- **Primary Visual Recommendation**: **`ui.status_track`** (5-stage horizontal readiness gate track: *Core Configuration → Data Migration → Vendor Integration [Focal Blocker] → Mock Cutover & Recon → Operational Sign-Off*) paired with lightweight scaffolding **`ui.kpi_strip`** above the track (4 headline indicators: *Mandatory Gates Passed `[TBD/TBD]`*, *Open Sev-1 Blockers `[TBD]`*, *Critical-Path Float `[TBD d]`*, *Weekly Burn `[TBD]`*).
- **Focus & Color Spec**: Routine gates in monochrome gray/black; **only** *Vendor Integration* highlighted in **Risk Red** (blocked focal node) and *Operational Sign-Off / Steering Gate* outlined in **Accent Blue** (decision threshold).
- **Concise Visible-Copy Outline** *(Target: ~95 words)*:
  - **KPI Strip**: Gates Passed: `[TBD/TBD]` | Critical Vendor Blockers: `[TBD]` | Remaining Float: `[TBD days]` | Weekly Run-Rate: `[TBD]`
  - **Status Track Nodes**:
    1. *Core ERP Build*: `[TBD Status — Complete / Minor Open]`
    2. *Data Migration*: `[TBD Status — Pending Final Load]`
    3. *Vendor Integration* **[BLOCKED — RED]**: Critical-path deliverable unresolved; blocks downstream regression.
    4. *Mock Cutover & Recon* **[AT RISK]**: Cannot certify blackout timing or penny-accurate balance sign-off.
    5. *Go/No-Go Freeze* **[ESCALATION GATE — BLUE]**: Executive vendor intervention and conditional baseline lock required before `[TBD Date]`.
  - **Bottom Takeaway Callout**: Holding an unverified date shifts vendor failure into live cutover risk; Steering Committee baseline rule and executive vendor notice required by `[TBD Date]`.
- **Source Footer**: *Program Master Readiness Tracker (`[TBD Version]`), Cutover Gate Criteria (`[TBD]`). Figures marked `[TBD]` pending V1–V4 verification.*

---

#### Slide 2 — Critical-Path Blocker Cascade & Blackout Window Collision
- **Core Question Answered**: How does the vendor blocker propagate across the critical path and compress mandatory cutover safeguards?
- **Header Style**: Double-layer header (concise topic title + penetrating judgment subtitle).
  - **Title**: *Critical-Path Slip & Blackout Impact*
  - **Subtitle**: *Vendor remediation lead time directly erodes mandatory regression and mock-cutover buffers, threatening collision with the `[TBD]` blackout window*
- **Primary Visual Recommendation**: **`ui.gantt_roadmap`** (2-track baseline-vs-projected critical-path schedule across 6 serial bars: *Vendor Patch (`t_fix`) → Integration/SIT (`t_sit`) → Full Regression (`t_reg`) → Mock Cutover & Recon (`t_mock`) → Go/No-Go Freeze Gate → Business Blackout Window (`W_max`)*, showing original baseline shadow bars vs. shifted projected bars and float exhaustion gap `L_rem - B_rem`).
- **Focus & Color Spec**: Original baseline shadow bars in light gray; routine internal tasks in dark gray; **only** the slipping vendor remediation bar and blackout collision marker in **Risk Red**; Go/No-Go Freeze vertical reference line in **Accent Blue**.
- **Concise Visible-Copy Outline** *(Target: ~100 words)*:
  - **Schedule Mechanics (Left Margin / Callouts)**:
    - Remaining Critical-Path Float (`B_rem`): `[TBD days]`
    - Required End-to-End Remediation (`L_rem`): `t_fix + t_sit + t_reg + t_mock = [TBD days]`
    - Feasibility Boundary: If `L_rem > B_rem`, full-scope baseline `[TBD]` is mathematically infeasible without skipping mandatory gates.
  - **Critical-Path Collision Note**: Compressing Mock Cutover or Rollback validation (`T_cut + T_rollback ≤ W_max`) is prohibited; business blackout calendar `[TBD]` dictates whether a slip shifts go-live incrementally (`+TBD wks`) or jumps to `[TBD Next Window]`.
  - **Verification Tag**: Raw vendor ETA & mock-cutover elapsed times pending Closure of V1 & V3.
- **Source Footer**: *Master Integrated Schedule (`[TBD]`), Corporate Blackout Calendar (`[TBD]`). Signed variance `ΔT = T_revised - T_baseline`.*

---

#### Slide 3 — Cross-Party Accountability Breakdown & Vendor Escalation Architecture
- **Core Question Answered**: Why has working-level remediation stalled, and what cross-party governance shift is required to unblock delivery?
- **Header Style**: Double-layer header.
  - **Title**: *Vendor Accountability & Escalation Chain*
  - **Subtitle**: *Working-level escalation loops have stalled without senior vendor engineering commitment; dual-track executive and contractual intervention is required*
- **Primary Visual Recommendation**: **`ui.swimlane_flow`** (4 Phase Columns: *1. Blocker Discovery → 2. Root-Cause & Fix Commitment → 3. Patch & Regression Verification → 4. Commercial Remedy & Gate Sign-Off*; 4 Pure Organizational Rows with 2-level `Entity | Team` grouping: `Client | ERP Program & Tech`, `Client | Procurement & Legal`, `Vendor | Delivery & Engineering`, `Vendor | Executive Sponsor`; dedicated bottom **`system_strip`** displaying *ERP Core / Integration Middleware / Defect & Runbook Tooling*).
- **Orthogonality & Color Spec**: Strict 2D orthogonality—columns strictly phases, rows strictly organizational entities, IT systems isolated in bottom `system_strip`. Monochrome flow arrows; **Risk Red** marks the stalled working-level vendor handoff loop; **Accent Blue** highlights the newly activated C-suite + Legal/Procurement escalation bypass channel.
- **Concise Visible-Copy Outline** *(Target: ~105 words)*:
  - **Stalled Working Loop (Red Callout)**: Project-level vendor tickets lack binding root-cause ETA (`[TBD days open]`); informal pressure has failed to mobilize senior vendor architects.
  - **Activated Executive Bypass (Blue Callout)**:
    - *Procurement & Legal*: Issue formal written Cure Notice & Reservation of Rights (prevents implied SLA waiver).
    - *Vendor Executive Sponsor*: Mandate dedicated senior engineering recovery squad at zero incremental fee within `[TBD hrs]`.
    - *ERP Program & Tech*: Enforce joint daily verification against raw defect and test-execution evidence—no reliance on verbal status.
  - **Rebuttal Point**: Dual-track governance separates commercial rights protection from collaborative engineering triage.
- **Source Footer**: *Vendor Governance Log (`[TBD]`), Executed MSA/SOW Escalation Provisions (Pending V4).*

---

#### Slide 4 — Strategic Options Tradeoff: Re-Baseline vs. Recovery Sprint vs. Phased Cutover
- **Core Question Answered**: How do the three feasible baseline paths compare across schedule certainty, operational risk, net cost, and commercial protection?
- **Header Style**: Claim-led executive title + assumption boundary subtitle.
  - **Title**: *Controlled Re-Baseline Minimizes Operational Tail Risk; Recovery Sprint and Phased Cutover Carry Strict Preconditions*
  - **Subtitle**: *As-Is vs. To-Be Option Tradeoff | Conditional on Pre-Freeze Verification Forks F1–F4 | Mandatory Reconciliation Gates Preserved Across All Options*
- **Primary Visual Recommendation**: **`ui.dimension_compare`** (3 Parallel Option Columns: *Option A: Controlled Re-Baseline* [Pill: `Default if L_rem > B_rem` — Accent Blue] | *Option B: Time-Boxed Recovery Sprint* [Pill: `High Risk / Conditional` — Risk Red] | *Option C: Phased / Scoped Cutover* [Pill: `Conditional on Decoupling` — Gray] × 5 Pure Orthogonal Rows: *Schedule Certainty*, *Cutover Operational Risk*, *Net Direct Cost Delta (`ΔC`)*, *Contractual Enforcement*, *Business Calendar Fit*).
- **Orthogonality & Spacing Spec**: Zero merged pipe-dimensions; zero row 1 header echoing; uniform metadata pills in column headers; vertical pill-to-text clearance ≥8px; body 14pt; As-Is vs. To-Be assumptions explicitly marked.
- **Concise Visible-Copy Outline** *(Target: ~115 words)*:
  - **Option A — Controlled Re-Baseline**: Highest certainty & lowest operational risk (full mock cutover preserved); incurs controlled burn `r_burn × ΔT` `[TBD]` partially offset by SLA credits `[TBD]`; strong contractual position via Reservation of Rights; subject to blackout slot V3.
  - **Option B — Recovery Sprint**: Holds `[TBD]` date only if `L_rem ≤ B_rem`; highest operational risk (zero buffer for regression); lowest direct cost if successful, severe abort cost if late fail; requires automated circuit breaker.
  - **Option C — Phased Cutover**: Holds core date `[TBD]` only if V2 verifies zero core ledger coupling & audit-approved manual controls; adds interim ops + Wave-2 rework cost `[TBD]`; requires formal SOW milestone carve-out.
- **Source Footer**: *As-Is Baseline (`[TBD]`); To-Be Projections Pending V1–V4 Cost, Coupling & Calendar Inputs. Direct cash delta `ΔC` excludes unquantified outage tail risk.*

---

#### Slide 5 — Conditional Go/No-Go Triage Rules & Baseline Circuit Breaker
- **Core Question Answered**: What pre-committed, objective rules automatically govern baseline selection once verification inputs close?
- **Header Style**: Double-layer header.
  - **Title**: *Conditional Baseline Triage & Circuit Breaker*
  - **Subtitle**: *Pre-committed IF-THEN decision gates remove subjective optimism bias and lock automatic fallback before the cutover freeze*
- **Primary Visual Recommendation**: **`ui.triage_flow`** (3 mutually exclusive horizontal conditional tracks: *IF Verified Condition → THEN Mandatory Execution Path & Operational Boundary → Final Approval Gate*, with clean vertical alignment of approval ownership).
- **Focus & Color Spec**: Monochrome structural tracks; **Risk Red** badge on Track 1 trigger (`L_rem > B_rem` / Core-Coupled) and circuit-breaker abort condition; **Accent Blue** highlight on the governing Steering Committee ratification gate.
- **Concise Visible-Copy Outline** *(Target: ~100 words)*:
  - **Track 1 (Default Re-Baseline Trigger — Red)**: `IF` `L_rem > B_rem` AND core-coupled (or blackout/rollback ceiling breached) → `THEN` Lock **Option A** to verified slot `[TBD]`; activate formal Cure Notice & SI retention buffer → `GATE`: Steering Committee Ratification.
  - **Track 2 (Conditional Hold Trigger — Gray)**: `IF` `L_rem ≤ B_rem` AND deterministic vendor fix verified by `[TBD Date]` → `THEN` Execute **Option B** daily-gated sprint; **auto-trigger Option A** if any interim test gate misses by >24 hrs → `GATE`: Executive Sponsor & Cutover Lead.
  - **Track 3 (Scoped Decoupling Trigger — Gray)**: `IF` core-decouplable AND Finance/Audit signs interim controls AND `ΔC`/risk beats Option A → `THEN` Execute **Option C** core cutover + contracted Wave-2 SOW → `GATE`: CFO & CIO Joint Sign-Off.
- **Source Footer**: *Applies Verification Checklist V1–V4; zero manual override permitted on Sev-1 blockers or reconciliation sign-off.*

---

#### Slide 6 — Steering Committee Decision Ask, Vendor Remedies & Immediate Next Steps
- **Core Question Answered**: What specific authorizations, owners, and deadlines are required from the Steering Committee now?
- **Header Style**: Claim-led decision title + governance deadline subtitle.
  - **Title**: *Approve Conditional Baseline Rule, Executive Vendor Notice, and Contingency Buffer Prior to Freeze*
  - **Subtitle**: *Steering Committee Escalation Decision Package | Hard Decision Deadline: `[TBD — ≥5 Working Days Pre-Freeze]`*
- **Primary Visual Recommendation**: **`ui.decision_ask`** (`tiered` focus layout — strictly tiered hierarchy, never a flat equal-weight table):
  - **Top Focal Card (P0 Primary Decision — Accent Blue Header + Red-Framed Deferral Box)**
  - **Middle Secondary Cards (P1 Enabling Authorizations — Light Gray Backed, 2 Columns)**
  - **Bottom Alignment Strip (P2 Coordination & Next 72-Hour Execution Plan — Lightweight Monochrome Strip)**
- **Focus & Color Spec**: Visual weight concentrated on P0 Focal Card (top); Risk Red strictly on the P0 "Consequence of Deferral" frame; P1 and P2 visually subordinate in clean grayscale.
- **Concise Visible-Copy Outline** *(Target: ~115 words)*:
  - **P0 — Primary Decision (Owner: Steering Committee Chair | Deadline: `[TBD]`)**: Ratify Conditional Baseline Triage Rule (Slide 5) and lock Option A / B / C upon V1–V4 closure.
    - *Consequence of Deferral [RED FRAME]*: Passing freeze date `[TBD]` without baseline lock forces testing shortcuts, blackout collision, and uncontrolled burn `[TBD/wk]`.
  - **P1-A — Vendor Escalation & Legal Notice (Owner: CIO, Procurement, Legal | Deadline: `[TBD +48 hrs]`)**: Initiate vendor C-suite escalation; issue formal Cure Notice & Reservation of Rights; mandate zero-fee vendor tiger team.
  - **P1-B — Contingency Continuity Envelope (Owner: CFO, Program Director | Deadline: `[TBD]`)**: Pre-authorize conditional budget `[TBD]` for SI/SME retention (Option A) or interim staffing (Option C), released strictly on verified fork outcome.
  - **P2 — Immediate Next Steps**: Close V1–V4 raw evidence sprint (`[TBD -48 hrs]`) → Execute formal Go/No-Go sign-off on verbatim checklist → Lock business blackout communications (`[TBD +5 days]`).
- **Source Footer**: *Formal Steering Committee Decision Record; supporting evidence ledgers and verbatim Go/No-Go form located in Backup Appendix.*

---

### Backup Appendix Group (`section: "backup"` — Separated by Backup Divider)

Non-essential reference tables, raw calculation notes, and operational sign-off templates are segregated here so the 6-slide main deck maintains maximum executive decision density.

| Backup Slide | Purpose & Audience Utility | Primary Visual Recommendation | Governance Notes |
| :--- | :--- | :--- | :--- |
| **Backup B1: Mandatory Go/No-Go Exit Criteria & Cutover Sign-Off Sheet** | Operational execution checklist preserving exact reconciliation thresholds, rollback timing gates, and formal executive signature blocks | **`ui.form_template`** (Verbatim operational sign-off form) | Preserves all mandatory fields, checkboxes, and sign-off lines verbatim; draft `[TBD]` thresholds annotated in red; exempt from standard 200-char/concise-copy cap while maintaining ≥9pt legibility. |
| **Backup B2: As-Is vs. To-Be Baseline Variance & Economic Recalculation Sheet** | Transparent audit trail separating As-Is baseline, Intervention Assumptions, and To-Be cost/schedule math (`ΔT`, `C_slip`, `C_alt`, `ΔC`) | **`ui.as_is_to_be`** paired with compact **`evidence_table`** (65% : 35% asymmetric split) | Records exact denominators, calendar-vs-working day units, sum-then-round runbook rules, and separates raw measurements from estimates. |
| **Backup B3: Pre-Meeting Raw Evidence & Verification Ledger** | Traceability register classifying all V1–V4 records across Supplied / Unavailable / Omitted / Out-of-Scope states | **`evidence_table`** (Pure orthogonal ledger) | Distinguishes raw system exports/contracts from derived management summaries; records exact custodians and verification deadlines. |
