# Archived Offline ML Experiments (`project/archive/ml-experiments/`)

- **Archived Date**: 2026-12-14 (Task `12-14-tool-first-doctor-parity-hardening`, User Decision A)
- **Reason**: Independent 2026-12-12 and 2026-12-14 forensic audits proved that these offline public-dataset ML scripts and weight files were either completely unwired (0 production callers), mathematically overridden/no-op in runtime, worse than majority-class baselines, suffered severe cross-domain false-block rates, or degraded live LLM token/latency efficiency without improving accuracy.
- **Architectural Replacement**: Replaced in `project/skill-src/` by the **Tool-First Self-Diagnosis Architecture** (`report_engine.py doctor`, `report_engine.py check-prose`, deterministic source grounding in `evidence_fidelity.py`, deterministic Kleene/VRC visual gates, and hardened `audit_checklist.py verify`).

## Archived Artifacts Inventory

| Archived Path | Former Location in `skill-src/` | Empirical Finding / Reason for Archival | Deterministic Production Replacement |
|---|---|---|---|
| `scripts/cde_cognitive_core.py` | `shared/scripts/cde_cognitive_core.py` | 1,350 LOC, 0 `.py` callers in runtime; CDE-07 benchmark had single-topology bias. | Direct BD `contradiction_frame` + `discovery_graph.py` + `bd_htr_handoff.py`. |
| `scripts/dmm_shadow.py` | `shared/scripts/dmm_shadow.py` | 1,002 LOC, 0 runtime callers; live benchmark showed −0.0020 accuracy delta at 4.20× tokens & 2.61× latency. | Deterministic `report_calculation.py` + exact `Fraction` analytics. |
| `scripts/quality_calibration.py` | `shared/scripts/quality_calibration.py` | 435 LOC, 0 runtime callers; 80% of loaded priors unused. | Objective `doctor` + `audit_checklist.py verify` hard blockers. |
| `scripts/presentation_composition_fit.py` | `how-to-report/scripts/presentation_composition_fit.py` | 110-dim logistic scorer had strictly 0 layout output effect (exhaustive search without early stop, ignored by `_select_trial`). | Deterministic relation topology ordering + `presentation_auto_layout.py` objective constraints. |
| `priors/bd_cde_priors.v1.json` | `shared/references/priors/bd_cde_priors.v1.json` | Only consumed by archived `cde_cognitive_core.py`. | N/A (archived with `cde_cognitive_core.py`). |
| `priors/stage3_rst_and_calibration_priors.v1.json` | `shared/references/priors/stage3_rst_and_calibration_priors.v1.json` | Only consumed by archived `quality_calibration.py`. | N/A (archived with `quality_calibration.py`). |
| `priors/item1_writing_argument_priors.v1.json` | `shared/references/priors/item1_writing_argument_priors.v1.json` | All 3 trained ML weight sets unread in runtime; only 5 static regex thresholds read. | Clean deterministic thresholds in `prose_lint.py` & `audit_checklist.py`. |
| `priors/audit_crossmodal_eval_priors.v1.json` | `shared/references/priors/audit_crossmodal_eval_priors.v1.json` | RAGTruth logistic weights had 85.7% `false_block_rate` on `Data2txt` and 0 runtime callers; only 5 static CALVI strings were copied into advisory output. | Pure deterministic `evidence_fidelity.py` (`locate_ungrounded_sentences`, `audit_chinese_financial_evidence`, built-in 5-item CALVI guardrails). |
| `priors/item2_visual_calibration_priors.v1.json` | `how-to-report/assets/design-system/item2_visual_calibration_priors.v1.json` | SlideAudit logistic holdout accuracy (85.0%) trailed majority-class baseline (86.7%); 3/4 defect models unread. | Deterministic `level1_hard_formula` clutter metrics + real OOXML/layout checks in `presentation_doctor.py`. |

## Retained Deterministic Math & Empirically Verified Components in `skill-src/`

- **Kept & Hardened**: `presentation_layout.py` (PLE-M02), `presentation_topology_pava.py` (PAVA), `presentation_route_ir.py` (A*), `presentation_topology.py` (Sugiyama), `presentation_chart_assets.py` (Sankey), `presentation_chart_thinkcell.py` (exact `Fraction` OLS/CAGR), `presentation_ui_styles.py` (de Casteljau Bezier + 4-layer skin), `visual-policy.json` (58 Kleene rules), `fact_disposition.py`, `discovery_graph.py`, `evidence_fidelity.py` (deterministic source grounding), and `facet_router.py` + `knowledge_pack.py` + `stage1_empirical_priors.v1.json` (empirically verified +28pp ZH / 6.08× EN retrieval gain).
