<div align="center">

# How-to-Report

**Native Editable PowerPoint Skill Suite for Claude Code, Codex, Cursor & Antigravity**

*Think first. Compile 100% native editable DrawingML across 4 Layout Style Eigenvalues. Audit in a clean context.*

<p>
  <strong>English</strong> · <a href="README_ZH.md">简体中文</a>
</p>

<p>
  <img src="https://img.shields.io/badge/Release-v1.7.0-0F4C81?style=flat-square" alt="Release v1.7.0" />
  <a href="https://github.com/River-Singer/How-to-Report/actions/workflows/ci.yml"><img src="https://img.shields.io/badge/CI-GitHub%20Actions-15803D?style=flat-square" alt="CI" /></a>
  <img src="https://img.shields.io/badge/PowerPoint-100%25%20Native%20DrawingML-0F4C81?style=flat-square" alt="100% Native DrawingML" />
  <img src="https://img.shields.io/badge/Bitmaps-%3Cp%3Apic%3E%20%3D%3D%200-15803D?style=flat-square" alt="Zero Bitmaps" />
  <img src="https://img.shields.io/badge/Layout%20Styles-4%20Eigenvalue%20Systems-0077C8?style=flat-square" alt="4 Layout Style Eigenvalue Systems" />
  <img src="https://img.shields.io/badge/Compute%20Gates-18%2F18%20PASS-15803D?style=flat-square" alt="18/18 Compute Gates PASS" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square" alt="Python 3.10+" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Non--Commercial%20v1.0-6B7280?style=flat-square" alt="License" /></a>
</p>

[4 Style Showcases](#4-layout-style-eigenvalue-showcases) · [Quick Start](#30-second-quick-start) · [Why HTR](#why-how-to-report) · [Platform Support](#platform-support) · [Point-Vector-Field v2 & Audit](#workflow--point-vector-field-v2-audit) · [Component Atlas](#component-atlas) · [Skills](#three-composable-skills) · [License](#license)

</div>

---

**How-to-Report (HTR)** splits executive deck creation into three verifiable engineering stages: **logic-first Business Discovery → computed layout & 100% native DrawingML compilation → clean-context blind audit**. Instead of recycling rigid slide templates, HTR decouples information skeletons from visual grammar via 5-dimensional **Layout Style Eigenvalues (`brief.layout_style`)** — letting one deck switch cleanly across four distinct visual languages:

- **`classic_grid` (Default Corporate & Executive)** — Pure `#FFFFFF` canvas, sharp 90° corners, crisp hairline boxes & left accent rails for boardrooms, JV reviews, and formal reporting
- **`soft_capsule_bento` (Soft Capsule Bento)** — Mist-blue `#F3F6FA` canvas, borderless white `rx=18` Bento tiles & stadium pill badges for product briefings and digital initiatives
- **`heterogeneous_topology` (Heterogeneous Chamfered Topology)** — Chamfered octagonal cards, hexagonal badges, twin-blade diamond watersheds & sweeping κ-curves for architecture and mechanism deep-dives
- **`frameless_swiss` (Frameless Swiss Editorial)** — Warm archival `#FAF9F5` paper, 90% borderless layout, fine hairlines & generous negative space for consulting briefs and strategy papers

> **Enterprise Master Safety Boundary**: Whenever a private corporate `.pptx` master (`brief.theme_pack`) is attached, HTR locks strictly to the corporate shell and restrained executive aesthetic — never letting public freeform styles override brand compliance.

---

## 4 Layout Style Eigenvalue Showcases

> Every preview below was compiled from **ONE identical sanitized `author.json`** by changing a single field (`brief.layout_style`) into pure native `.pptx` (`<p:pic> == 0`), then rendered directly through **Microsoft PowerPoint COM** with zero post-processing.

### One Deck · Four Design Languages Side by Side

<img src="docs/images/showcase/style-eigenvalues-4way.png" alt="Side-by-side comparison of the exact same slide rendered in classic_grid, soft_capsule_bento, heterogeneous_topology, and frameless_swiss" width="100%" />

### Style 01 · Classic Grid

Pure white canvas, 0px crisp corners, disciplined borders, and deep-navy structural rails built for formal management and cross-cultural reviews. [`Download native .pptx`](examples/layout-styles-showcase/HTR_Style01_Classic_Grid.pptx)

<img src="docs/images/showcase/style-01-classic-grid.png" alt="Style 01 Classic Grid 4-slide Microsoft PowerPoint COM showcase" width="100%" />

### Style 02 · Soft Capsule Bento

Mist-blue `#F3F6FA` ground lifting borderless `rx=18` white Bento containers, stadium capsule pills, and soft connectors for clean modern readability. [`Download native .pptx`](examples/layout-styles-showcase/HTR_Style02_Soft_Capsule_Bento.pptx)

<img src="docs/images/showcase/style-02-soft-capsule-bento.png" alt="Style 02 Soft Capsule Bento 4-slide Microsoft PowerPoint COM showcase" width="100%" />

### Style 03 · Heterogeneous Topology

Breaks rectangle monotony with chamfered octagons, hexagonal index badges, diamond watershed hubs, elliptical orbits, and sweeping κ-curve connectors. [`Download native .pptx`](examples/layout-styles-showcase/HTR_Style03_Heterogeneous_Topology.pptx)

<img src="docs/images/showcase/style-03-heterogeneous-topology.png" alt="Style 03 Heterogeneous Topology 4-slide Microsoft PowerPoint COM showcase" width="100%" />

### Style 04 · Frameless Swiss

Warm archival `#FAF9F5` paper, 90% borderless typography, fine editorial hairlines, and Gestalt spacing that mirrors top-tier consulting monographs. [`Download native .pptx`](examples/layout-styles-showcase/HTR_Style04_Frameless_Swiss.pptx)

<img src="docs/images/showcase/style-04-frameless-swiss.png" alt="Style 04 Frameless Swiss 4-slide Microsoft PowerPoint COM showcase" width="100%" />

<details>
<summary><b>Expand: Bilingual Quantitative Charts (IBCS Waterfalls) &amp; Cognitive-Gaze Curves</b></summary>

<br />

<table>
  <tr>
    <td width="50%">
      <img src="docs/images/showcase/exec-en-waterfall.png" alt="English executive waterfall contingency slide" />
      <br /><sub><b>English Executive Mode (<code>Arial</code> · <code>en-US</code>)</b>: 5-step IBCS Waterfall bridge + funding rail + explicit non-decision boundary</sub>
    </td>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-waterfall.png" alt="Chinese executive waterfall bridge slide" />
      <br /><sub><b>Chinese Editorial Mode (<code>Microsoft YaHei</code> · <code>zh-CN</code>)</b>: plain-language Waterfall labels + per-seat bridge breakdown</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-gaze-flow.png" alt="Cognitive-Gaze κ-Curve flow track" />
      <br /><sub><b>Cognitive-Gaze Flow (<code>ui.kappa_flow_track</code>)</b>: native <i>G</i>² κ-Curve guiding reading flow straight to the red bottleneck</sub>
    </td>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-gaze-funnel.png" alt="Convergent strategy funnel arc" />
      <br /><sub><b>Convergent Strategy Map (<code>ui.convergent_funnel_arc</code>)</b>: pain points converge via smooth native arcs into quantified outcomes</sub>
    </td>
  </tr>
</table>

</details>

---

## 30-Second Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/River-Singer/How-to-Report.git
pip install -r How-to-Report/skills/how-to-report/runtime/ppt-engine/requirements.txt
```

### 2. Verify Locally in 10 Seconds (Build All 4 Decks Yourself)

```bash
python How-to-Report/examples/layout-styles-showcase/build_4styles_showcase.py
```

Open any generated `.pptx` in Microsoft PowerPoint or Keynote and press **`Ctrl+A`**: every chamfered polygon, rounded Bento card, Bézier vector arrow, timeline, and textbox is **100% native editable DrawingML (`<p:pic> == 0`)** — click to edit text, drag nodes, or recolor freely.

### 3. Hand the Skill to Your AI Agent

Paste this prompt into **Claude Code, Codex, Cursor, or Antigravity**:

```text
First read [repo-path]/skills/how-to-report/SKILL.md, then build an executive presentation from [source-materials-path]:
- Audience: [e.g., Executive Committee / Architecture Review Board / Client Leadership]
- Objective: [e.g., Align on Q3 budget trade-off / explain platform operating model]
- Language: [English / Chinese]
- Layout Style: [classic_grid (default) / soft_capsule_bento / heterogeneous_topology / frameless_swiss]
- Corporate Template: [Optional: local company .pptx master — locks corporate branding automatically]
- Output Directory: [Any writable directory outside the repo]

Start with the 6-axis Business Discovery memo (with L1–L4 Source Trust Ledger) to align on logic and page count, then compile a 100% native editable PPTX and run the clean-context blind audit ([repo-path]/skills/report-audit/SKILL.md).
```

> **Natural-Language Style Triggers**: Just ask your agent for a *"Soft Capsule Bento product briefing"*, *"Heterogeneous Topology architecture review"*, or *"Frameless Swiss strategy brief"* — it automatically maps your request to `brief.layout_style`.

---

## Core Capabilities & Scenarios

- **Logic Before Slides (6-Axis BD + `L1–L4` Source Ledger)**: Distills messy docs, notes, and Excel sheets into a structured memo (`report-plan.md`) with verified evidence tiers (`L1` exports/contracts > `L2` signed specs > `L3` unverified AI notes) before drawing a single slide.
- **Full Native Visual Library**: Ships **92 UI blocks** (**66 elastic topologies** + 6 executive diagram archetypes + 3 playbook manual blocks + 2 real-image evidence blocks), **68 FT charts**, **25 page templates**, **24 visual skins**, and **82 semantic vector icons** — driven by bit-exact (`0.0 ULP`) pure-Python text measurement to guarantee zero overflow.
- **Cross-Cultural Bilingual Tracks & Glossary Guard**: English executive decks use `Kicker + Action Title` front-loaded syntax; Chinese institutional decks use concise nominal headers and conditional framing; `brief.glossary` eliminates cross-slide terminology drift automatically.
- **Corporate Master Extraction + Live Excel/CSV Refresh**: Extracts any local company `.pptx` master into a locked `Theme Pack` and refreshes numbers/charts directly from linked `.xlsx`/`.csv` ranges.

| Reporting Scenario | `report_type` | Recommended `layout_style` | Key HTR Safeguards |
|---|---|---|---|
| **Budget & Investment Decisions** | `decision` | `classic_grid` | IBCS waterfall bridges + side-by-side trade-offs + counter-evidence on screen |
| **Executive Briefings & Capability Rollouts** | `explain` | `classic_grid` / `soft_capsule_bento` | Scenario-first storytelling + plain-language jargon guard |
| **System Architecture & Mechanism Design** | `proposal` | `heterogeneous_topology` | Chamfered/curved topologies + native editable flows & swimlanes |
| **Strategy & Consulting Advisory** | `advisory` | `frameless_swiss` | Independent peer benchmarks + policy anchors + editorial whitespace |
| **Root-Cause Diagnosis & Postmortems** | `diagnosis` | `classic_grid` | `t-1 → t0 → BAU` causal chain + fishbone/watershed contrast |
| **Branded Enterprise Delivery** | Any | `theme_pack` (auto-locked) | Preserves corporate master cover/closing, confidentiality bar & fonts |

---

## Why How-to-Report?

| Dimension | Web-First AI Slide Tools<br><sub>(Gamma, Tome, Canva AI)</sub> | HTML / Markdown Slides<br><sub>(Marp, Slidev, HTML-to-PPT)</sub> | **How-to-Report (HTR)**<br><sub>(Agent Skill + Computed Layout + Native DrawingML)</sub> |
|---|---|---|---|
| **Starting Point** | Prompt directly into generic cards | Manual outline & copywriting | **6-axis Business Discovery memo + `L1–L4` Source Trust Ledger** |
| **PowerPoint Editability** | Complex diagrams flatten to static PNGs | Browser-first; brittle PPTX exports | **100% Native DrawingML (`<p:pic> == 0`) — every shape, arrow & text edits cleanly** |
| **Visual Variety** | 3–4 recycled web templates | Hand-coded CSS / HTML per slide | **4 Layout Style Eigenvalues + 92 UI blocks + 68 FT charts via 1 config switch** |
| **Corporate Branding & Data** | Generic web themes; manual re-typing | Hard to match company `.pptx` masters | **Local `.pptx` Theme Pack extraction + one-click `.xlsx`/`.csv` refresh** |
| **Quality Assurance** | None (author grades itself) | Manual visual inspection | **Deterministic `measure`/`doctor` + Point-Vector-Field v2 + SHA-256 Blind Audit** |

---

## Platform Support

Built on plain Markdown `SKILL.md` contracts and a self-contained pure-Python runtime — works out of the box with any local-file AI agent:

| Platform | Integration | Notes |
|---|---|---|
| **Claude Code** | Point to `skills/how-to-report/SKILL.md` & `skills/report-audit/SKILL.md` | Full clean-context subagent blind audit |
| **Antigravity** | Direct workspace skill loading across `how-to-report` & `report-audit` | Supports native Windows PowerPoint COM checks |
| **Codex / OpenCode** | Clone repo and reference `SKILL.md` in prompt | O(1) batch `schema` & `deliver` CLI |
| **Cursor / Windsurf** | Add `skills/` to workspace or Rules | Writes outputs cleanly to any external directory |

---

## Workflow & Point-Vector-Field v2 Audit

### 1. Five-Step Rail + Clean-Context Blind Audit Gate

```mermaid
flowchart LR
    A["0. 6-Axis BD Intake<br/>bd_cli.py compile<br/>Logic-first memo"] --> B["1. O(1) Route & Schema<br/>route + batch schema<br/>Pick layout_style"]
    B --> C["2. Computed Layout & Build<br/>measure --compact → deliver<br/>100% Native PPTX"]
    C --> D["3. Blind Handoff<br/>inspect-brief + real PNGs<br/>No author draft plan"]
    D --> E["4. Clean-Context Auditor<br/>(report-audit)<br/>Macro · PVF v2 · Micro"]
    E -->|"Broken logic / Gravity flip /<br/>Graph mismatch / Hash fail"| F["HARD BLOCK<br/>Surgical revise"]
    E -->|"All checks verified"| G["Approved for Delivery"]
```

### 2. Point-Vector-Field v2 (`point_vector_field.py v2.0`)

Beyond overflow and fact verification, HTR evaluates visual composition from first principles by abstracting every slide into weighted **Information Points** and **Explicit + Implicit Directed Vectors**:

1. **Whitespace Field & Visual Center of Mass (VCoM)**: Computes mass-weighted visual centroid (`visual_center_of_mass`), `gravity_bias`, negative-space ratio, and minimum inter-node gap — automatically flagging top-heavy slides where the primary conclusion is visually buried (`PV_INTENT_VISUAL_GRAVITY_MISMATCH`) or overcrowded (`PV_FIELD_CROWDING_SUFFOCATION`).
2. **Quantitative Gestalt 4-Law Grouping**: Automatically detects perceived visual chunks and implicit dark-lines across frameless and structured canvases using Proximity, Similarity, Continuity, and Closure.
3. **Semantic-vs-Visual Graph Isomorphism Check**: Verifies that rendered vector topology matches the declared rhetorical intent — catching parallel options mistakenly drawn as a serial arrow chain, causal slides missing directional flow, open broken cycles, and inverted convergent-to-divergent arrows (`PV_GRAPH_ISOMORPHISM_MISMATCH`).

### 3. Four Layout Style Eigenvalue Profiles

| Eigenvalue Axis | `classic_grid` | `soft_capsule_bento` | `heterogeneous_topology` | `frameless_swiss` |
|---|---|---|---|---|
| **$E_1$ Shape Grammar** | Sharp 0px rectangles | `rx=18` tiles + stadium pills | Chamfered octagons + hex + diamond | 90% borderless + editorial hairlines |
| **$E_2$ Ground & Surface** | Pure `#FFFFFF` + framed cards | Mist `#F3F6FA` + borderless white | Pure `#FFFFFF` + angled facets | Warm `#FAF9F5` paper + bare copy |
| **$E_3$ Vector Connectors** | Crisp orthogonal arrows | Soft rounded connectors | Elliptical orbits + sweeping κ-curves | Fine 0.8–1.2px Swiss hairlines |
| **$E_4$ Spatial Density** | Compact executive grid | Airy Bento gutters | High-tension focal clustering | Generous archival whitespace |
| **$E_5$ Corporate Lock** | Compatible with all masters | Yields automatically to `theme_pack` | Yields automatically to `theme_pack` | Yields automatically to `theme_pack` |

---

## Component Atlas

<details>
<summary><b>Expand: 92 UI Blocks, 68 FT Charts &amp; 82 Semantic Vector Icons</b></summary>

<br />

<table>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/05-argument-diagram-blocks.png" alt="Process, swimlane, BPMN gateway, and causal attribution diagrams" />
      <br /><sub><b>Flows, Swimlanes, BPMN Gateways &amp; Causal Maps</b></sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/07-roadmap-value-blocks.png" alt="Comparison matrices, RACI grids, AS-IS/TO-BE comparisons, and decision cards" />
      <br /><sub><b>Comparison Matrices, RACI, AS-IS/TO-BE &amp; Tiered Decision Cards</b></sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/08-ft-charts-compare-rank.png" alt="68 Financial Times quantitative charts" />
      <br /><sub><b>68 FT Quantitative Charts</b> (Waterfalls, Sankey, Marimekko, PCHIP curves &amp; variance callouts)</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/11-semantic-icons-gallery.png" alt="82 semantic vector icons" />
      <br /><sub><b>82 Semantic Vector Icons</b> (bilingual lookup &amp; free native recoloring)</sub>
    </td>
  </tr>
</table>

</details>

<details>
<summary><b>Expand: Direct CLI Reference (Storybook / Corporate Theme Extraction / Excel Refresh)</b></summary>

```bash
# List the 4 Layout Style Eigenvalues & 24 visual skins
python -B skills/how-to-report/scripts/report_engine.py discover --styles

# Route a slide intent to matching native topologies & charts
python -B skills/how-to-report/scripts/report_engine.py route --intent "Double-edged sword comparison converging to two goals"

# Export offline interactive Storybook browser for all 92 UI blocks & 68 FT charts
python -B skills/how-to-report/scripts/report_engine.py storybook-export --output /abs/work/storybook

# Extract a reusable corporate Theme Pack from a local .pptx master
python -B skills/how-to-report/scripts/report_engine.py draft --extract-theme /abs/corp-master.pptx --output /abs/work/theme-pack

# Preflight measure -> atomic deliver (build --for-audience + doctor + export; add --com on PowerPoint hosts)
python -B skills/how-to-report/scripts/report_engine.py measure --compact --input /abs/work/author.json
python -B skills/how-to-report/scripts/report_engine.py deliver --input /abs/work/author.json --output /abs/work/built --pptx /abs/work/report.pptx

# Refresh charts & numbers from linked Excel (.xlsx) or CSV ranges
python -B skills/how-to-report/scripts/report_engine.py refresh --input /abs/work/author.json --output /abs/work/author.refreshed.json

# Clean-context blind audit verification gate
python -B skills/report-audit/scripts/audit_checklist.py inspect-brief --build-dir /abs/work/built
python -B skills/report-audit/scripts/audit_checklist.py verify --checklist /abs/work/audit-checklist.json --results /abs/work/audit-results.json
```

</details>

---

## Three Composable Skills

Built from a single source of truth (`skill-src/`) into three self-contained skill bundles. **Install `how-to-report` and `report-audit` together** to enable the clean-context blind audit gate (installing `how-to-report` alone must disclose that independent audit was skipped):

| Skill Bundle | When to Use | Entry Point |
|---|---|---|
| **How-to-Report** | End-to-end flow from raw materials → logic-first memo → 4-style 100% native editable PPTX | [skills/how-to-report/SKILL.md](skills/how-to-report/SKILL.md) |
| **Business Discovery** | Clarify ambiguous business problems, verify facts, and map decision forks before making slides | [business-discovery/SKILL.md](business-discovery/SKILL.md) |
| **Report Audit** | Clean-context three-scale blind audit (`Macro → Point-Vector-Field v2 → Micro`) for any deck | [skills/report-audit/SKILL.md](skills/report-audit/SKILL.md) |

Core docs: [Architecture Baseline](docs/architecture-baseline.md) · [Component Storybook](skills/how-to-report/references/ppt-storybook.md) · [Reporting Standard](skills/how-to-report/references/report-standard.md) · [Point-Vector Diagram Grammar](skills/how-to-report/references/diagram-generative-grammar.md)

<details>
<summary><b>Contributor Build &amp; SSOT Verification Commands</b></summary>

Edit sources strictly under `skill-src/` (never hand-edit packaged `skills/` or `business-discovery/`), then rebuild and verify:

```bash
python -X utf8 tools/package_skills.py build
python -X utf8 tools/package_skills.py check
python -X utf8 tools/package_skills.py export-bd
python -X utf8 tools/package_skills.py check-bd
python -X utf8 evaluation/tools/eval_infra.py check-private-boundary
```

</details>

---

## License

This project is licensed under the **How-to-Report Non-Commercial Source-Available License v1.0** — see [LICENSE](LICENSE) for full terms:

- **Free for Non-Commercial Use**: Personal study, academic research, and non-commercial evaluation are free to download, run, and modify while retaining copyright notices, `LICENSE`, and [THIRD_PARTY_NOTICES.md](skills/how-to-report/THIRD_PARTY_NOTICES.md).
- **Commercial Use Requires Written Authorization**: Production use inside for-profit organizations, commercial consulting/client delivery, integration into commercial software/SaaS/APIs/Agent platforms, paid training, or commercial redistribution requires prior written permission.
- **Commercial Licensing & Inquiries**: [allenxujianyang@outlook.com](mailto:allenxujianyang@outlook.com)
