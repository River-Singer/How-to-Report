<div align="center">

# How-to-Report

**AI Presentation & Executive Report Skill for Claude Code, Codex, Cursor & Antigravity**

*Think first. Build 100% native editable PowerPoint (DrawingML). Audit in a clean context.*

<p>
  <strong>English</strong> · <a href="README_ZH.md">简体中文</a>
</p>

<p>
  <img src="https://img.shields.io/badge/Release-v1.0.0-0F4C81" alt="Release v1.0.0" />
  <a href="https://github.com/River-Singer/How-to-Report/actions/workflows/ci.yml"><img src="https://github.com/River-Singer/How-to-Report/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/PowerPoint-100%25%20Native%20DrawingML-0F4C81" alt="100% Native DrawingML" />
  <img src="https://img.shields.io/badge/Bitmaps-%3Cp%3Apic%3E%20%3D%3D%200-15803D" alt="Zero Bitmaps" />
  <img src="https://img.shields.io/badge/Compute%20Gates-18%2F18%20PASS-15803D" alt="18/18 Compute Gates PASS" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB" alt="Python 3.10+" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Non--Commercial%20v1.0-6B7280" alt="License" /></a>
</p>

[Why HTR](#why-existing-ai-ppt-tools-fall-short) · [10s Proof](#verify-it-locally-in-10-seconds) · [Executive Slides](#real-executive-slides-en--zh) · [Clean-Context Audit](#clean-context-three-scale-audit) · [Native Vector Engine](#ppt-engine-native-drawingml-vector-compiler) · [Comparison](#how-how-to-report-compares) · [Quick Start](#quick-start-with-your-ai-agent) · [License](#license)

<br />

<img src="docs/images/showcase/native-editable-demo.gif" alt="Ctrl+A in Microsoft PowerPoint 16.0 revealing 100% native editable DrawingML vectors, rotated textboxes, and 1,027 open cubic Bezier curves" width="920" />

<sub>Real captures from <b>Microsoft PowerPoint 16.0</b> — zero pasted images (<code>&lt;p:pic&gt; == 0</code>), every curve, layer, chart bar, and rotated text label is natively selectable and editable (<code>SaveCopyAs</code> roundtrip <code>MAE = 0.00000</code>).</sub>

</div>

---

## Why Existing AI PPT Tools Fall Short

If you have ever tried generating a real boardroom deck with an AI slide tool, you already know the three failure modes:

1. **Pretty pictures you cannot edit** — Complex visuals are flattened into static PNGs or mangled SVG imports; the moment your manager asks to tweak one label or color, you have to rebuild the slide from scratch.
2. **Templates dictating your thinking** — Three recycled bullet layouts force real trade-offs, architectures, and cost breakdowns to be truncated or turned into walls of text.
3. **Confident hallucinations with zero verification** — The same LLM that invents a chart also grades its own deck and declares it "ready to present."

**How-to-Report (HTR)** is a composable Agent Skill suite backed by a pure-Python computed-layout and OOXML DrawingML compiler (**`ppt-engine`**). Instead of prompting an LLM to dump text onto generic slides, it separates reporting into three verifiable stages:

- **1. Logic Before Slides**: Synthesize raw docs, notes, and spreadsheets into a structured, fact-checked written plan (`report-plan.md`) with a typed Source Trust Ledger (`L1–L4`) — exposing missing data and core trade-offs before rendering a single slide.
- **2. Content Drives Visual Form**: Match argument structure to **89 UI blocks** (**63 elastic topologies** + **3 executive layout primitives** `section_band`/`structured_list_card`/`paired_evidence_card` + **5 native curve / layered-polygon / digital-tree gaze blocks** + **3 playbook manual blocks** + **2 first-class real-image blocks**), **68 FT charts**, **25 page templates**, **24 visual skins**, and **82 semantic vector icons** — with computed text measurement, automatic bilingual (`en-US` / `zh-CN`) adaptation, local corporate `.pptx` Theme Pack extraction, and live Excel/CSV data refresh.
- **3. 100% Native DrawingML + Blind Independent Audit**: Export pure native PowerPoint shapes, tables, and charts (`<p:pic> == 0`), then hand the finished deck to a **clean-context auditor** that verifies reading-order deductive closure (`scanpath_deduction`) and signs a SHA-256 hash-bound verdict that blocks unverified delivery.

### What's New in `v1.0.0` (Milestone Release)

- **~10× Faster Deterministic Engine**: Bit-exact (`0.0 ULP` across all `1,114,112` Unicode code points) ASCII/CJK text-width & grapheme fast-paths + LRU memoization cut `measure --compact` (`6.70s → 0.68s`, **9.9×**), `doctor` (`8.18s → 0.76s`, **10.8×**), and `build` (`15.41s → 3.00s`, **5.1×**).
- **Zero-Pathfinding Compiler & Consulting Advisory Mode (`report_type: "advisory"`)**: O(1) batch `schema`, `inspect-inputs`, `geojson-svg` offline maps, and `bd_cli.py compile` eliminate script source-reading; new Deloitte/McKinsey/BCG-grade **Consulting Advisory Mode** supports `external_benchmark` / `policy_mandate` dual-anchor ledgers, Target Operating Model architecture, and Horizon 1/2/3 roadmaps.
- **18/18 Locked Compute + `ub-mode` Verification Standard**: Verified against a pre-locked 16-dimension + Uncle Bob `ub-mode` standard (`99.26%` line coverage, `86.36%` AST mutation kill rate, `90.91%` `CRAP < 10`, `0.0508` AST DRY similarity, `0` Unicode differential mismatches).
- **5-Goal Full-Meridian Benchmark (32 Slides · 1,687 Native Shapes · 0 COM Overflows)**: Verified end-to-end across all 5 reporting goals (`decision` EN, `decision` ZH, `diagnosis` ZH, `governance` ZH, `advisory` ZH) via Author → True-Blind Audit → Surgical Revise and Microsoft PowerPoint 16.0 COM export.

---

## Verify It Locally in 10 Seconds

Don't take screenshots on faith. Run one command to compile a **48 KB, 3-slide, 9-layer procedural vector `.pptx`** with zero external assets and zero bitmaps:

```bash
git clone https://github.com/River-Singer/How-to-Report.git
pip install -r How-to-Report/skills/how-to-report/runtime/ppt-engine/requirements.txt
python How-to-Report/examples/ppt-engine-native-vector/build_procedural_aerospace.py \
  --out-dir ./demo-out --work-dir ./demo-work
```

Open `./demo-out/HTR_Procedural_Aerospace_Vector.pptx` in PowerPoint or Keynote:
- Press **`Ctrl+A`** on Slide 2 — all **118 mechanical shapes** light up with individual selection handles (`334` `<a:custGeom>` vectors, `<p:pic> == 0`).
- Double-click **`HTR-V1`**, **`STAGE-1`**, or **`ORBITAL`** — they are native rotated PowerPoint textboxes (`Bahnschrift`), not outlines.
- Check Slide 3 — all **8 semantic layers** explode cleanly with zero jagged cutouts.

---

## Real Executive Slides (EN & ZH)

All four slides below were generated end-to-end by an AI agent from raw synthetic briefs and tables using HTR **v0.50.0**, then rendered through Microsoft PowerPoint 16.0. Every chart bar, $G^2$ κ-Curve connector, KPI card, and text box is natively editable:

<table>
  <tr>
    <td width="50%">
      <img src="docs/images/showcase/exec-en-waterfall.png" alt="English executive waterfall contingency slide generated by HTR v0.50.0" />
      <br /><sub><b>English Executive Mode (<code>Arial</code> · <code>en-US</code>)</b><br />5-step IBCS Waterfall bridge + structured funding rail + explicit <code>Backup</code> non-decision boundary</sub>
    </td>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-gaze-flow.png" alt="Chinese Cognitive-Gaze κ-Curve flow track highlighting bottleneck stage" />
      <br /><sub><b>Cognitive-Gaze Flow (<code>ui.kappa_flow_track</code>)</b><br />Native <i>G</i>² κ-Curve spline guiding visual flow directly to the red bottleneck callout (Stage 03)</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-gaze-funnel.png" alt="Chinese Cognitive-Gaze convergent funnel arc mapping pain points to outcomes" />
      <br /><sub><b>Convergent Strategy Map (<code>ui.convergent_funnel_arc</code>)</b><br />Three fragmented pain points converge via smooth native arcs into one platform hub and two quantified outcomes</sub>
    </td>
    <td width="50%">
      <img src="docs/images/showcase/exec-zh-waterfall.png" alt="Chinese executive IBCS waterfall bridge slide generated by HTR v0.50.0" />
      <br /><sub><b>Chinese Editorial Mode (<code>Microsoft YaHei</code> · <code>zh-CN</code>)</b><br />Plain-language Waterfall labels, 14pt body/takeaway SSOT, and clean per-seat bridge math</sub>
    </td>
  </tr>
</table>

---

## Clean-Context Three-Scale Audit

Most AI workflows suffer from **self-certification bias**: the author model sees its own intent, fills in missing logical leaps mentally, and stamps "PASS." HTR replaces honor-system review with a cryptographically bound, zero-trust audit loop:

```mermaid
flowchart LR
    A["Author Agent<br/>(how-to-report)"] -->|1. Build native PPTX + locked checklist| B["audit-checklist.json<br/>SHA-256 bound<br/>(author cannot mark pass)"]
    B -->|2. Blind handoff<br/>no author draft plan| C["Clean-Context Auditor<br/>(report-audit)"]
    C -->|"3. inspect-brief → scaffold → fill<br/>Macro · Meso (scanpath_deduction) · Micro"| D["audit-results.json<br/>SHA-256 bound to<br/>checklist + author + PPTX"]
    D --> E{"audit_checklist.py<br/>verify"}
    E -->|"Hash mismatch / skipped check /<br/>broken scanpath deduction"| F["HARD BLOCK<br/>Fix & rebuild"]
    E -->|"All checks verified"| G["Approved for Delivery"]
```

- **Macro Scale (Narrative & Audience)**: Can a blind reader infer the exact reporting goal, audience decision boundary, and storyline from the slides alone?
- **Meso Scale (`scanpath_deduction` Hard Gate)**: Following natural reading order (top-left → top-right → lower evidence), can the reader **logically deduce** the headline KPIs and claims from the charts/tables below? If a slide claims a per-seat saving in Row 1 while Row 2 shows unrelated total counts with missing denominators, the auditor marks `deductive_closure: "broken"` and `verify` **hard-blocks delivery** even if every chart renders cleanly.
- **Micro Scale (Fact, Carrier & Layout Fidelity)**: Enforces source fidelity against `L1–L4` ledgers, prevents wrong visual carriers (e.g., cramming arithmetic tables into topology cards), and checks overflow, overlap, and minimum font thresholds.

---

## How How-to-Report Compares

| Dimension | Web-First AI Slide Tools<br><sub>(Gamma, Tome, Canva AI)</sub> | Markdown / Script Slides<br><sub>(Marp, Slidev, raw `python-pptx`)</sub> | **How-to-Report (HTR)**<br><sub>(Agent Skill + Native DrawingML Engine)</sub> |
|---|---|---|---|
| **Starting Point** | Prompt directly to slides | Manual layout & copywriting | **Logic-first memo + Source Trust Ledger (`L1–L4`)** |
| **PowerPoint Editability** | Exported `.pptx` often flattens diagrams or breaks text boxes | HTML-first (no native PPTX) or brittle hand-coded coordinates | **100% Native DrawingML (`<p:pic> == 0`, roundtrip `MAE = 0.00000`)** |
| **Visual Expressiveness** | Fixed web cards & basic charts | Developer/code-centric layouts | **83 UI blocks · 68 FT charts · 25 templates · 24 skins · κ-Curve engine** |
| **Enterprise Branding & Data** | Web themes; manual copy-paste updates | Custom CSS / ad-hoc scripts | **Extract local corporate `.pptx` Theme Pack + live `.xlsx`/`.csv` refresh** |
| **Quality Assurance** | None (model self-approves) | Manual human review | **Deterministic `measure`/`doctor` + SHA-256 Clean-Context Blind Audit** |
| **Best Fit** | Fast visual drafts in browser | Technical talks & live coding | **High-stakes executive, consulting, and architecture decks editable in PowerPoint** |

---

## `ppt-engine`: Native DrawingML Vector Compiler

To prove that `ppt-engine` does not hit a ceiling on complex graphics, we stress-tested its pure-Python DrawingML pipeline (`<a:cubicBezTo>` + `<a:lnTo>` + `<a:gradFill>` + `<p:grpSp>` + native rotated `<p:txBody>`) on two extreme benchmarks — **0 bitmaps (`<p:pic> == 0`)**, verified on **Microsoft PowerPoint 16.0** with **`MAE = 0.00000` / `Max Diff = 0`** across SaveCopyAs roundtrips:

- **Pure-Python Curve & Skeleton Pipeline (`presentation_curve_fit.py`)**: Sub-pixel Marching Squares contours, nested hole trees (no unsupported `evenodd`), Zhang-Suen thinning + directional junction tracing into open strokes, Taubin smoothing, Philip Schneider least-squares cubic Bézier fitting, and **κ-Curves (Yan et al., SIGGRAPH 2017 — exact $G^2$ curvature extrema elevated losslessly to `<a:cubicBezTo>`)**. Powers both elastic diagrams (`ui.kappa_flow_track`, `milestone_wave`) and custom domain skins (`brief.custom_skin`).
- **Semantic Layer DAG & Rotated Native Text (`presentation_layered_polygons.py`)**: Solves topological occlusion order automatically, applies acute-angle-clamped seam bleed (`apply_seam_bleed`) to eliminate anti-aliasing hairlines, and outputs native rotated textboxes (`kind="text"`) in either nested layer groups (`preserve_layer_groups`) or directly editable canvas objects (`ungroup_root`).

### Stress Test 1: 3-Tier Illustration Benchmark (Line Art → Flat Cel → Perspective/Shadow/Native Gradients)

Non-commercial technical benchmark featuring fan-art recreations of *Remilia & Flandre Scarlet* (Touhou Project). Every slide compiles to **0 bitmaps (`<p:pic> == 0`)** and passes Microsoft PowerPoint 16.0 SaveCopyAs roundtrip with **`MAE = 0.00000`**. Reproducible script: [`build_scarlet_3tier.py`](examples/ppt-engine-native-vector/build_scarlet_3tier.py).

| Tier | Downloadable Native PPTX | Size | DrawingML Metrics (Slide 1) | Engineering Findings & Honest Boundary |
|---|---|---|---|---|
| **Tier 1 · Pure Line Art** | [`Scarlet_Sisters_01_LineArt_OpenCurves.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_01_LineArt_OpenCurves.pptx) | 289 KB | `1,027` open `<a:noFill/>` curves · `1,579` `<a:cubicBezTo>` · `<p:pic> == 0` | Crisp hair/lace/wing detail; 100% true transparency (zero white cover masks); every stroke drags & recolors independently |
| **Tier 2 · Flat Cel Illustration** | [`Scarlet_Sisters_02_FlatCel_Vector.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_02_FlatCel_Vector.pptx) | 815 KB | `796` seam-bled fill shapes + `739` transparent open strokes · `5,952` `<a:cubicBezTo>` | Classic cel separation (flat fills + open ink overlay), zero seam gaps, `PSNR = 18.97 dB` |
| **Tier 3 · Complex Key Visual** | [`Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx`](examples/ppt-engine-native-vector/Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx) | 1.98 MB | `2,111` native shapes · **`185` native `<a:gradFill>` linear gradients** + **`10` radial halos** · `14,360` `<a:cubicBezTo>` | Residual coarse-to-fine vector pyramid (`PSNR = 20.30 dB`); strong perspective & lighting. **Honest boundary**: within a ~2,100-shape slide budget, ~8px wide-shot eyes and soft volumetric fog look painterly rather than photorealistic |

<table>
  <tr>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-slide-01.png" alt="Tier 1 Line Art: 1,027 transparent open cubic Bezier curves" />
      <br /><sub><b>Tier 1 · Pure Line Art</b><br /><code>1,027</code> open <code>&lt;a:cubicBezTo&gt;</code> curves directly on canvas</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-slide-01.png" alt="Tier 2 Flat Cel: 796 fill shapes plus 739 open ink strokes" />
      <br /><sub><b>Tier 2 · Flat Cel Illustration</b><br /><code>796</code> seam-bled fills + <code>739</code> open ink strokes, 0 bitmaps</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-slide-01.png" alt="Tier 3 Key Visual: 185 native linear gradients and 10 radial halos" />
      <br /><sub><b>Tier 3 · Perspective &amp; Gradients</b><br /><code>185</code> native <code>&lt;a:gradFill&gt;</code> + <code>10</code> radial halos, <code>14,360</code> Bézier segments</sub>
    </td>
  </tr>
  <tr>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-slide-02.png" alt="Tier 1 transparency verification on warm paper backdrop" />
      <br /><sub><b>True Transparency Proof</b><br />Placed on warm parchment — zero white mask patches</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-slide-03.png" alt="Tier 2 exploded cel layers: color fills vs open ink lines" />
      <br /><sub><b>Cel Layer Breakdown</b><br />Left: <code>796</code> solid fills · Right: <code>739</code> transparent ink strokes</sub>
    </td>
    <td width="33.3%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-slide-03.png" alt="Tier 3 coarse-to-fine native gradient pyramid breakdown" />
      <br /><sub><b>Gradient Pyramid Breakdown</b><br />Left: <code>L01</code> 421 base gradients · Right: <code>+L02</code> 1,141 mid-tone lighting</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>Expand: PowerPoint 16.0 <code>Ctrl+A</code> Selection Proof &amp; Procedural Aerospace Breakdown (48 KB)</b></summary>

<table>
  <tr>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t1-ppt-ui-selectall.png" alt="PowerPoint 16.0 Ctrl+A on 1,027 open curves" />
      <br /><sub><b>Tier 1 · PowerPoint <code>Ctrl+A</code></b>: all 1,027 open curves light up</sub>
    </td>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t2-ppt-ui-selectall.png" alt="PowerPoint 16.0 Ctrl+A on 1,535 flat cel shapes" />
      <br /><sub><b>Tier 2 · PowerPoint <code>Ctrl+A</code></b>: 1,535 fills and ink strokes directly editable</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/scarlet-t3-ppt-ui-selectall.png" alt="PowerPoint 16.0 Ctrl+A on 2,111 native gradient shapes" />
      <br /><sub><b>Tier 3 · PowerPoint <code>Ctrl+A</code></b>: 2,111 native gradients, curves &amp; halos</sub>
    </td>
    <td width="50%">
      <img src="examples/ppt-engine-native-vector/previews/aerospace-ppt-ui-selectall.png" alt="PowerPoint 16.0 Ctrl+A on 48 KB procedural aerospace deck" />
      <br /><sub><b>Procedural Aerospace (48 KB) · PowerPoint <code>Ctrl+A</code></b>: 118 mechanical parts + native rotated <code>Bahnschrift</code> textboxes (<a href="examples/ppt-engine-native-vector/HTR_Procedural_Aerospace_Vector.pptx">download .pptx</a>)</sub>
    </td>
  </tr>
</table>

</details>

> Full reproduction steps: [`examples/ppt-engine-native-vector/README.md`](examples/ppt-engine-native-vector/README.md) · [`svg-asset-pipeline.md`](skills/how-to-report/references/svg-asset-pipeline.md)

---

## Visual Component Atlas (176 Registered Assets + 82 Semantic Icons)

Every diagram, connector, chart, and icon below exports to native editable PowerPoint geometry:

<table>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/05-argument-diagram-blocks.png" alt="Process, swimlane, BPMN gateway, and causal attribution diagrams" />
      <br /><sub><b>Flows, Swimlanes, BPMN Gateways &amp; Causal Maps</b> (auto-routed connectors across multi-track layouts)</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/07-roadmap-value-blocks.png" alt="Comparison matrices, RACI grids, AS-IS/TO-BE comparisons, and tiered decision cards" />
      <br /><sub><b>Comparison Matrices, RACI, AS-IS/TO-BE &amp; Tiered Decision Cards</b></sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/08-ft-charts-compare-rank.png" alt="68 Financial Times quantitative charts including waterfalls, marimekko, sankey, and scatter regressions" />
      <br /><sub><b>68 FT Quantitative Charts</b> (Waterfall bridges, Sankey flows, Marimekko, PCHIP curves &amp; variance callouts)</sub>
    </td>
    <td width="50%">
      <img src="skills/how-to-report/assets/design-system/contact-sheets/11-semantic-icons-gallery.png" alt="82 semantic vector icons including IT and network architecture symbols" />
      <br /><sub><b>82 Semantic Vector Icons</b> (including IT/cloud architecture symbols; bilingual lookup &amp; free recoloring)</sub>
    </td>
  </tr>
</table>

---

## Quick Start with Your AI Agent

### 1. Clone & Install

```bash
git clone https://github.com/River-Singer/How-to-Report.git
pip install -r How-to-Report/skills/how-to-report/runtime/ppt-engine/requirements.txt
```

### 2. Hand the Skill to Claude Code, Codex, Cursor, or Antigravity

Paste this prompt into any AI coding agent with local file access:

```text
First read [repo-path]/skills/how-to-report/SKILL.md, then build an executive presentation from [source-materials-path]:
- Audience: [e.g., VP / Architecture Review Board / Steering Committee]
- Objective: [e.g., Align on Q3 budget trade-off or approve migration option B]
- Language: [English / Chinese]
- Corporate template: [Optional: path to your local company .pptx master]
- Output directory: [Any writable directory outside the repo]

Start by writing the logic-first report plan (with source trust tags) for confirmation, then build a 100% native editable PPTX and run the clean-context independent audit ([repo-path]/skills/report-audit/SKILL.md).
```

> You do not need to memorize any CLI flags. Once your agent loads `SKILL.md`, it orchestrates discovery, layout measurement, native `.pptx` compilation, PNG rendering, and clean-context audit verification automatically.

<details>
<summary><b>Expand: Offline Storybook Browser &amp; Direct CLI Reference (Optional)</b></summary>

```bash
# Export an offline interactive Storybook browser for all 89 UI blocks & 68 FT charts
python -B skills/how-to-report/scripts/report_engine.py storybook-export --output /abs/work/storybook

# Route a reporting intent to candidate topologies, charts, and skins
python -B skills/how-to-report/scripts/report_engine.py route --intent "Compare three migration options on cost, risk, and timeline"

# Discover templates, skins, charts, and UI blocks
python -B skills/how-to-report/scripts/report_engine.py discover --templates
python -B skills/how-to-report/scripts/report_engine.py discover --styles

# Extract a reusable Theme Pack from your own company .pptx master
python -B skills/how-to-report/scripts/report_engine.py draft --extract-theme /abs/corp-master.pptx --output /abs/work/theme-pack

# Preflight measure -> compile native PPTX -> deterministic doctor check
python -B skills/how-to-report/scripts/report_engine.py measure --input /abs/work/author.json
python -B skills/how-to-report/scripts/report_engine.py build --for-audience --geometry-policy computed \
  --input /abs/work/author.json --output /abs/work/built --pptx /abs/work/report.pptx --render-pngs
python -B skills/how-to-report/scripts/report_engine.py doctor --input /abs/work/author.json --pptx /abs/work/report.pptx

# Refresh numbers and charts from linked local Excel (.xlsx) or CSV ranges
python -B skills/how-to-report/scripts/report_engine.py refresh --input /abs/work/author.json --output /abs/work/author.refreshed.json

# Clean-context audit verification gate
python -B skills/report-audit/scripts/audit_checklist.py inspect-brief --build-dir /abs/work/built
python -B skills/report-audit/scripts/audit_checklist.py verify --checklist /abs/work/audit-checklist.json --results /abs/work/audit-results.json
```

</details>

---

## Three Composable Skills

Built from a single source of truth (`skill-src/`) into three self-contained skill bundles. **Install `how-to-report` and `report-audit` together** to enable the clean-context blind audit gate (installing `how-to-report` alone must disclose that independent audit was skipped):

| Skill Bundle | When to Use | Entry Point |
|---|---|---|
| **How-to-Report** | End-to-end flow from messy materials → logic-first report plan → 100% native editable PPTX | [skills/how-to-report/SKILL.md](skills/how-to-report/SKILL.md) |
| **Business Discovery** | Clarify ambiguous business problems, verify facts, and map decision forks without building slides yet | [business-discovery/SKILL.md](business-discovery/SKILL.md) |
| **Report Audit** | Clean-context three-scale blind review (`Macro → Meso scanpath_deduction → Micro`) for any deck | [skills/report-audit/SKILL.md](skills/report-audit/SKILL.md) |

Core design docs: [Architecture Baseline](docs/architecture-baseline.md) · [Component Storybook](skills/how-to-report/references/ppt-storybook.md) · [Reporting Standard](skills/how-to-report/references/report-standard.md) · [Diagram Logic & Focus](skills/how-to-report/references/diagram-logic-and-focus.md)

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
