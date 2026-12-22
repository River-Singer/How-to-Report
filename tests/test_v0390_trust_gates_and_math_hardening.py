#!/usr/bin/env python3
"""Comprehensive regression tests for HTR v0.39.0 (2026-12-12 Independent Review Closure).

Locks every verified P0/P1 counterexample across all 4 Batches:
- Batch 1: VRC & segmentation pre-expansion pass-through + not_assessed on empty,
           fact_disposition value/empty-scopes/type-error hard blocking,
           audit_checklist fake-receipt/placeholder/empty-A8/failed-additional/stale-sibling blocking,
           full _compiler_identity() coverage.
- Batch 2: Source 4-date provenance hash sensitivity, live {{fact:id}} binding across UI blocks & notes,
           and unverified completion claim (`status='done'` on window_closed/unverified facts) blocking.
- Batch 3: Post-export PPTX XML character counting + small-font/ellipsis tracking, shared SlideAudit visual
           feature extractor (real union/overlap/alignment/sibling-focal), quality_calibration missing model_id
           refusal, and stage4_ablation_scorer empty-sheet missing_cases fix.
- Batch 4: CDE evidence reachability & inapplicable isolation, exact affine boundary & zero-coeff decision flip,
           well-founded grounded TMS cycle retraction, strict bool + source-lineage learning gate, monotonic
           M_q distortion across budgets, and multi-topology equal-budget CDE-07 evaluation.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT / "archive" / "ml-experiments" / "scripts"
EVAL_TOOLS = PROJECT / "evaluation" / "tools"
STAGE4_DIR = PROJECT / "evaluation" / "stage4-ablation-handoff"

for p in (ARCHIVE_SCRIPTS, HTR_SCRIPTS, SHARED_SCRIPTS, EVAL_TOOLS, STAGE4_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_checklist as ac  # noqa: E402
import cde_cognitive_core as cde  # noqa: E402
import cde_evaluation_engine as cde_eval  # noqa: E402
import fact_disposition as fd  # noqa: E402
import presentation_compiler as pc  # noqa: E402
import presentation_copy_budget as pcb  # noqa: E402
import presentation_segmentation as ps  # noqa: E402
import presentation_sources as psrc  # noqa: E402
import presentation_visual_features as pvf  # noqa: E402
import presentation_vrc as vrc  # noqa: E402
import quality_calibration as qc  # noqa: E402
import report_engine as re_cli  # noqa: E402
import stage4_ablation_scorer as s4  # noqa: E402


def _make_b_like_doc(*, feedback_sla_val: str = "7个工作日内反馈", include_fact_bindings: bool = True) -> dict:
    sla_token = "{{fact:feedback_sla}}" if include_fact_bindings else feedback_sla_val
    return {
        "schema_version": "0.1",
        "project_id": "v0390-trust-e2e",
        "revision": 1,
        "brief": {
            "audience": "内部评审",
            "decision_goal": "核查进度与机制",
            "palette_id": "classic",
            "execution_ledger_verified": False,
        },
        "sources": [
            {
                "id": "src-notice",
                "title": "活动通知",
                "issued_date": "2026-11-13",
                "planned_date": "2026-11-16",
            }
        ],
        "facts": {
            "feedback_sla": {
                "value": feedback_sla_val,
                "source_ref": "src-notice",
                "epistemic_state": "scheduled",
                "modality": "mandatory",
            },
            "branch_list_cap_long_identifier": {
                "value": "≤5个",
                "source_ref": "src-notice",
                "epistemic_state": "scheduled",
                "modality": "mandatory",
            },
        },
        "pages": [
            {
                "id": "cover",
                "kind": "layout",
                "intent": "cover",
                "page_role": "cover",
                "job": "封面",
                "notes": "封面备注。",
                "blocks": [
                    {
                        "id": "cov",
                        "block": "template_design",
                        "design": "design.cover/split",
                        "content": {
                            "eyebrow": "专题工作汇报",
                            "hero_title": "年度进展与核查安排",
                            "author": "汇报组",
                            "date": "2026年12月12日",
                        },
                    }
                ],
            },
            {
                "id": "p5-flow",
                "kind": "layout",
                "intent": "process",
                "job": "四阶段收敛与分流",
                "notes": f"支部须在{sla_token}核实受理。",
                "blocks": [
                    {
                        "id": "h5",
                        "block": "slide_header",
                        "kicker": "交付机制",
                        "title": "四阶段收敛与分流",
                        "takeaway": f"全链执行{sla_token}并由问题库承接未入选事项",
                    },
                    {
                        "id": "st5",
                        "block": "stack",
                        "gap": 10,
                        "items": [
                            {
                                "id": "fl5",
                                "block": "process_flow",
                                "nodes": [
                                    {"id": "n1", "kind": "step", "lane": 0, "label": "1.动员", "note": "每名党员≥1条"},
                                    {"id": "n2", "kind": "step", "lane": 0, "label": "2.对标", "note": "差距与建议"},
                                    {"id": "n3", "kind": "step", "lane": 0, "label": "3.支部", "note": "清单{{fact:branch_list_cap_long_identifier}}＋分析卡" if include_fact_bindings else "清单≤5个＋分析卡"},
                                    {"id": "n4", "kind": "step", "lane": 0, "label": "4.党委", "note": "清单≤3"},
                                    {"id": "n5", "kind": "step", "lane": 0, "label": "5.报告", "note": "民主生活会"},
                                    {"id": "n6", "kind": "step", "lane": 1, "col": 3, "label": "问题库", "note": "未入选分流"},
                                ],
                                "edges": [
                                    {"from": "n1", "to": "n2", "label": "收集表"},
                                    {"from": "n2", "to": "n3", "label": "差距清单"},
                                    {"from": "n3", "to": "n4", "label": "支部清单"},
                                    {"from": "n4", "to": "n5", "label": "入选≤3"},
                                    {"from": "n4", "to": "n6", "label": "未入选"},
                                ],
                            },
                            {
                                "id": "k5",
                                "block": "kpi_strip",
                                "items": [
                                    {"label": "逐人底线", "value": "≥1", "unit": "条/人"},
                                    {"label": "反馈要求", "value": sla_token, "unit": ""},
                                ],
                            },
                        ],
                    },
                    {"id": "f5", "block": "source_footer", "text": "来源：通知（2026-11-13）"},
                ],
            },
            {
                "id": "p6-gantt",
                "kind": "layout",
                "intent": "decision",
                "job": "排期与待核重点",
                "notes": f"按{sla_token}核对各笔记录。",
                "blocks": [
                    {
                        "id": "h6",
                        "block": "slide_header",
                        "kicker": "排期核查",
                        "title": "四阶段排期与待核重点",
                        "takeaway": f"按{sla_token}逐笔核查收件状态并推进第二阶段对标",
                    },
                    {
                        "id": "sp6",
                        "block": "split",
                        "ratios": [1.5, 1.0],
                        "column_gap": 18,
                        "items": [
                            {
                                "id": "gt6",
                                "block": "gantt_roadmap",
                                "focus_role": "context",
                                "focus_tag": "通知排期",
                                "start": "2026-11-16",
                                "end": "2027-02-28",
                                "status_date": "2026-12-11",
                                "tasks": [
                                    {"id": "t1", "group": "一阶段", "name": "动员查题", "start": "2026-11-16", "end": "2026-11-30", "owner": "党委支部"},
                                    {"id": "t2", "group": "二阶段", "name": "对标KPI", "start": "2026-12-01", "end": "2026-12-31", "owner": "支部党委", "tone": "focus"},
                                    {"id": "t3", "group": "三阶段", "name": "组织生活会", "start": "2027-01-01", "end": "2027-01-27", "owner": "党支部"},
                                    {"id": "t4", "group": "四阶段", "name": "党委汇总", "start": "2027-01-28", "end": "2027-02-28", "owner": "基层党委"},
                                ],
                                "milestones": [
                                    {"date": "2026-11-16", "label": "11/16"},
                                    {"date": "2026-12-31", "label": "12/31"},
                                    {"date": "2027-01-27", "label": "1/27"},
                                    {"date": "2027-02-28", "label": "2月底"},
                                ],
                                "dependencies": [
                                    {"from": "t1", "to": "t2"},
                                    {"from": "t2", "to": "t3"},
                                    {"from": "t3", "to": "t4"},
                                ],
                            },
                            {
                                "id": "st6",
                                "block": "status_track",
                                "orientation": "vertical",
                                "focus_role": "focal",
                                "focus_tag": "核查待办",
                                "items": [
                                    {"label": "受理反馈记录", "status": "risk", "note": "待核"},
                                    {"label": "第一阶段台账", "status": "active", "note": "待核"},
                                    {"label": "第二阶段对标", "status": "active", "note": "12/31前"},
                                ],
                            },
                        ],
                    },
                    {"id": "f6", "block": "source_footer", "text": "来源：通知（2026-11-13）"},
                ],
            },
        ],
    }


class TestV0390TrustGatesAndMathHardening(unittest.TestCase):
    # --- Batch 1A: VRC & Segmentation ---
    def test_01_vrc_empty_returns_not_assessed_and_bare_nested_process_flow_catches_causal_overclaim(self) -> None:
        empty_page = {"id": "p0", "blocks": [{"id": "h", "block": "slide_header", "title": "概览", "takeaway": "汇总情况"}]}
        r_empty = vrc.audit_cross_modal_fidelity(empty_page)
        self.assertEqual(r_empty["detected_visual_tasks"], [])
        self.assertEqual(r_empty["status"], "not_assessed")

        # Bare `process_flow` nested inside `stack.items` with causal claim MUST detect VT09_PROCESS & flag overclaim
        nested_page = {
            "id": "p1",
            "blocks": [
                {"id": "h", "block": "slide_header", "title": "结论", "takeaway": "材料调整直接导致工期缩短"},
                {
                    "id": "st",
                    "block": "stack",
                    "items": [
                        {
                            "id": "fl",
                            "block": "process_flow",
                            "nodes": [{"id": "a", "label": "步骤1"}, {"id": "b", "label": "步骤2"}],
                            "edges": [{"from": "a", "to": "b"}],
                        }
                    ],
                },
            ],
        }
        r_nested = vrc.audit_cross_modal_fidelity(nested_page)
        self.assertIn("VT09_PROCESS", r_nested["detected_visual_tasks"])
        self.assertEqual(r_nested["status"], "review_recommended")
        self.assertTrue(any(f["code"] == "causal_overclaim_on_non_causal_visual" for f in r_nested["findings"]))

    # --- Batch 1B: Multi-scene fact_disposition hard gates ---
    def test_02_fact_disposition_catches_value_field_empty_scopes_and_bad_types(self) -> None:
        # 1) Fact stored under `facts.f_int.value` (not `text`) leaked onto slide MUST be caught
        doc_val = {
            "brief": {"scene_brief": {"audience_relation": "external", "decision_task": "demo", "allowed_scopes": ["public"]}},
            "facts": {
                "f_int": {"value": "内部采购底价为18万元", "disclosure_scope": "internal_only"},
            },
            "fact_disposition": [
                {"fact_id": "f_int", "disposition": "excluded_unauthorized", "reason": "内部价格不得对外", "page_ids": []}
            ],
            "pages": [
                {"id": "p1", "blocks": [{"id": "h", "block": "slide_header", "title": "说明", "takeaway": "内部采购底价为18万元"}]}
            ],
        }
        out_val = fd.audit_deck_fact_disposition(doc_val)
        self.assertEqual(out_val["check_state"], "checked")
        self.assertGreaterEqual(len(out_val["unauthorized_leak_hits"]), 1)
        self.assertGreater(out_val["blocking_violation_count"], 0)

        # 2) Restricted fact with empty allowed_scopes MUST block (not 0 blockers)
        doc_empty_scope = copy.deepcopy(doc_val)
        doc_empty_scope["brief"]["scene_brief"]["allowed_scopes"] = []
        out_es = fd.audit_deck_fact_disposition(doc_empty_scope)
        self.assertEqual(out_es["check_state"], "config_error")
        self.assertGreater(out_es["blocking_violation_count"], 0)

        # 3) Invalid field types (`requires_co_visible: 123`, `forbidden_tokens: True`) MUST emit config_error + blocker
        doc_bad_type = copy.deepcopy(doc_val)
        doc_bad_type["facts"]["f_int"]["requires_co_visible"] = 123
        doc_bad_type["facts"]["f_int"]["forbidden_tokens"] = True
        out_bt = fd.audit_deck_fact_disposition(doc_bad_type)
        self.assertEqual(out_bt["check_state"], "config_error")
        self.assertGreaterEqual(len(out_bt["config_errors"]), 2)
        self.assertGreater(out_bt["blocking_violation_count"], 0)
        # Also via audit_checklist wrapper: NEVER silently downgraded to configured=False, blocking=0!
        via_ac = ac._compute_fact_disposition_checks(doc_bad_type)
        self.assertEqual(via_ac["check_state"], "config_error")
        self.assertGreater(via_ac["blocking_violation_count"], 0)

    # --- Batch 1C + Batch 2 + Batch 3: E2E Compile, Fact Binding, PPTX XML Count, Visual Features, Audit Hardening ---
    def test_03_e2e_vrc_fact_binding_pptx_count_visual_features_and_audit_counterexamples(self) -> None:
        # Compiler identity must include topologies, copy budget, VRC, and audit scripts
        ident = pc._compiler_identity()
        for req_mod in (
            "presentation_ui_topologies.py",
            "presentation_ui_topologies_ext.py",
            "presentation_copy_budget.py",
            "presentation_vrc.py",
            "presentation_visual_features.py",
            "audit_checklist.py",
        ):
            self.assertIn(req_mod, ident)

        with tempfile.TemporaryDirectory(prefix="v0390-e2e-") as td:
            root = Path(td)
            doc1 = _make_b_like_doc(feedback_sla_val="7个工作日内反馈", include_fact_bindings=True)
            a1 = root / "author1.json"
            a1.write_text(json.dumps(doc1, ensure_ascii=False, indent=2), encoding="utf-8")
            b1 = root / "built1"
            p1 = root / "out1.pptx"
            rc1 = re_cli.main([
                "build", "--input", str(a1), "--output", str(b1),
                "--pptx", str(p1), "--for-audience", "--geometry-policy", "computed",
            ])
            self.assertEqual(rc1, 0)

            # 1) Verify VRC & Segmentation actually saw P5 (6 nodes, 5 edges) & P6 (4 tasks, 3 deps) post-build!
            diag = json.loads((b1 / "content-diagnostics.json").read_text(encoding="utf-8"))
            by_pid = {p["page_id"]: p for p in diag["pages"]}
            p5_attn = by_pid["p5-flow"]["attention_contract"]
            self.assertIn("VT09_PROCESS", p5_attn["cross_modal_fidelity"]["detected_visual_tasks"])
            p5_targets = {t["block_id"]: t for t in p5_attn["cognitive_segmentation"]["visual_targets"]}
            self.assertEqual(p5_targets["fl5"]["node_count"], 6)
            self.assertEqual(p5_targets["fl5"]["edge_count"], 5)

            p6_attn = by_pid["p6-gantt"]["attention_contract"]
            self.assertIn("VT11_DEPENDENCY", p6_attn["cross_modal_fidelity"]["detected_visual_tasks"])
            p6_targets = {t["block_id"]: t for t in p6_attn["cognitive_segmentation"]["visual_targets"]}
            self.assertEqual(p6_targets["gt6"]["task_count"], 4)
            self.assertEqual(p6_targets["gt6"]["dependency_count"], 3)

            # 2) Verify Shared Visual Features: real union area (>0.20, not 2.47%!) & sibling focal (<1.0 since right is narrower!)
            p6_vf = p6_attn["visual_features"]["raw"]
            self.assertGreater(p6_vf["union_occupied_ratio"], 0.20)
            self.assertGreater(p6_vf["total_chars"], 100)
            self.assertEqual(p6_attn["focal_dominance_method"], "declared_focal_vs_context_siblings")
            self.assertLess(p6_attn["focal_dominance_ratio"], 1.0)

            # 3) Verify Post-Export PPTX XML char counting reconciles accurately
            cl_path = b1 / "validation" / "audit-checklist.json"
            cl = json.loads(cl_path.read_text(encoding="utf-8"))
            self.assertNotIn("cover", cl["a8_triggered_pages"])
            self.assertIn("p5-flow", cl["a8_triggered_pages"])
            self.assertIn("p6-gantt", cl["a8_triggered_pages"])
            cl_p6 = next(p for p in cl["pages"] if p["page_id"] == "p6-gantt")
            self.assertGreater(cl_p6["copy_review"]["rendered_pptx_chars"], cl_p6["copy_review"]["author_estimated_chars"])

            # 4) Verify Fact Strong Binding: changing ONLY facts.feedback_sla.value changes BOTH slide XML AND notes XML!
            doc2 = copy.deepcopy(doc1)
            doc2["facts"]["feedback_sla"]["value"] = "5个工作日内书面答复"
            a2 = root / "author2.json"
            a2.write_text(json.dumps(doc2, ensure_ascii=False, indent=2), encoding="utf-8")
            b2 = root / "built2"
            p2 = root / "out2.pptx"
            rc2 = re_cli.main([
                "build", "--input", str(a2), "--output", str(b2),
                "--pptx", str(p2), "--for-audience", "--geometry-policy", "computed",
            ])
            self.assertEqual(rc2, 0)
            with ZipFile(p1) as z1, ZipFile(p2) as z2:
                s2_old = z1.read("ppt/slides/slide2.xml").decode("utf-8")
                s2_new = z2.read("ppt/slides/slide2.xml").decode("utf-8")
                self.assertIn("7个工作日内反馈", s2_old)
                self.assertIn("5个工作日内书面答复", s2_new)
                self.assertNotEqual(s2_old, s2_new)
            n2_old = (b1 / "notes" / "total.md").read_text(encoding="utf-8")
            n2_new = (b2 / "notes" / "total.md").read_text(encoding="utf-8")
            self.assertIn("7个工作日内反馈", n2_old)
            self.assertIn("5个工作日内书面答复", n2_new)

            # 5) Verify unverified completion claim (`status='done'` while execution_ledger_verified=False) is HARD BLOCKED
            doc_fake_done = copy.deepcopy(doc1)
            doc_fake_done["pages"][2]["blocks"][1]["items"][1]["items"][0]["status"] = "done"
            a3 = root / "author_bad_done.json"
            a3.write_text(json.dumps(doc_fake_done, ensure_ascii=False, indent=2), encoding="utf-8")
            rc_bad = re_cli.main([
                "build", "--input", str(a3), "--output", str(root / "built_bad"),
                "--pptx", str(root / "bad.pptx"), "--for-audience", "--geometry-policy", "computed",
            ])
            self.assertNotEqual(rc_bad, 0)

            # 6) Audit Verifier 3 Counterexamples:
            scaf = ac.build_audit_scaffold(cl_path, build_dir=b1, pptx_path=p1)
            # Fill minimal valid audit first
            valid_res = copy.deepcopy(scaf)
            valid_res["auditor"].update(blind_first_read=True, method="独立干净子代理盲读与PNG逐页复核", viewed_png_pages=["cover", "p5-flow", "p6-gantt"])
            for oid, _ in ac.CORE_OBJECTIVES:
                valid_res["objectives"][oid].update(status="pass", note="已核源无误")
            for hr in valid_res["objectives"]["A3_narrative_voice"].get("headline_reviews", []):
                hr.update(
                    summarization_assessment=f"{hr['page_id']} 主副标题提炼了本页核心业务判断",
                    declarative_assessment=f"{hr['page_id']} 表述完整自然，无电报式残句",
                    verdict="pass",
                    suggested_rewrite=None,
                )
            for cc in valid_res["objectives"]["A5_visual_craft"].get("carrier_challenges", []):
                cc.update(
                    cognitive_role="流程与排期机制呈现(diagram)",
                    competing_alternatives=[{"modality": "table", "candidate": "ui.evidence_table", "comparison": "纯表无法直觉表达流转与时间跨度"}],
                    enrichment_check="图面元素完整无遮挡",
                    verdict="keep",
                    rationale=f"{cc['page_id']} 所选图示贴合本页任务",
                )
            valid_res["objectives"]["A8_cognitive_translation"].update(status="pass", note="已逐页核对图示与原意")
            for pchk in valid_res["objectives"]["A8_cognitive_translation"]["page_checks"]:
                pchk.update(preserved=[f"{pchk['page_id']} 核心事实保留"], simplified=["标签精简"], omitted=[], critical_distortion=False)
            valid_res["gate_status"] = "pass"
            valid_res["notes"] = "独立复核完成"
            ok_ver = ac.verify_audit_results(cl_path, valid_res, build_dir=b1, pptx_path=p1)
            self.assertEqual(ok_ver["gate_status"], "pass")
            self.assertTrue(ok_ver["status_stages"]["delivery_approved"])

            # Counterexample A: Spoofed build_dir with ONLY fake engine-receipt.json matching input_sha256 -> MUST FAIL
            spoof_dir = root / "spoof_built"
            spoof_dir.mkdir()
            (spoof_dir / "engine-receipt.json").write_text(
                json.dumps({"project_id": cl["project_id"], "revision": cl["revision"], "input_sha256": cl["input_sha256"]}),
                encoding="utf-8",
            )
            with self.assertRaises(ac.AuditValidationError):
                ac.verify_audit_results(cl_path, valid_res, build_dir=spoof_dir, pptx_path=p1)

            # Counterexample B: Empty A8 lists (`preserved=[]`, `simplified=[]`, `omitted=[]`) -> MUST FAIL
            empty_a8 = copy.deepcopy(valid_res)
            empty_a8["objectives"]["A8_cognitive_translation"]["page_checks"][0].update(preserved=[], simplified=[], omitted=[])
            with self.assertRaisesRegex(ac.AuditValidationError, "empty preserved"):
                ac.verify_audit_results(cl_path, empty_a8, build_dir=b1, pptx_path=p1)

            # Counterexample C: Failing additional_check (`status='fail'`, `findings=[]`) -> MUST BLOCK (cannot pass!)
            fail_add = copy.deepcopy(valid_res)
            fail_add["additional_checks"] = [{"id": "slide_reduction_review", "status": "fail", "findings": [], "note": "存在可合并重复页"}]
            with self.assertRaisesRegex(ac.AuditValidationError, "overclaims"):
                ac.verify_audit_results(cl_path, fail_add, build_dir=b1, pptx_path=p1)
            fail_add["gate_status"] = "blocked"
            ver_fa = ac.verify_audit_results(cl_path, fail_add, build_dir=b1, pptx_path=p1)
            self.assertEqual(ver_fa["computed_gate_status"], "blocked")
            self.assertIn("slide_reduction_review", ver_fa["failed_additional_checks"])

            # Counterexample D: Stale sibling measure receipt from another revision flags evidence_completeness
            (root / "measure-stale.json").write_text(
                json.dumps({"project_id": cl["project_id"], "revision": 99, "input_sha256": "0" * 64}),
                encoding="utf-8",
            )
            ver_stale = ac.verify_audit_results(cl_path, valid_res, build_dir=b1, pptx_path=p1)
            self.assertEqual(ver_stale["evidence_completeness"], "incomplete")
            self.assertFalse(ver_stale["status_stages"]["delivery_approved"])

    # --- Batch 2 Source 4-Date Hash Sensitivity ---
    def test_04_source_manifest_hash_changes_when_source_dates_change(self) -> None:
        d1 = {"sources": [{"id": "s1", "title": "党校安排", "issued_date": "2026-09-17", "planned_date": "2026-09-22"}]}
        d2 = {"sources": [{"id": "s1", "title": "党校安排", "issued_date": "2026-09-17", "planned_date": "2026-09-25"}]}
        s1 = psrc.SourceSnapshot(d1)
        s2 = psrc.SourceSnapshot(d2)
        self.assertNotEqual(s1.receipt["sha256"], s2.receipt["sha256"])

    # --- Batch 3 Visual Features Overlap + Calibration Missing Model ID + Stage4 Empty Missing Rate ---
    def test_05_visual_features_real_overlap_and_stage4_empty_sheet_missing_rate(self) -> None:
        # Overlapping rectangles MUST produce non-zero overlap_pair_ratio (never hardcoded 0.0)
        vf = pvf.compute_normalized_visual_features(
            [(0.1, 0.1, 0.4, 0.4), (0.2, 0.2, 0.4, 0.4)],
            text_box_count=2, visual_box_count=0, total_chars=120,
        )
        self.assertGreater(vf["raw"]["overlap_pair_ratio"], 0.0)

        # quality_calibration: omitted model_id MUST NOT apply registered temperature
        mock_priors = {"akr06_split_language_calibration": {"model_id": "wpbench_7d_logreg_v1", "recommended_temperatures": {"zh": 1.4}}}
        cal_missing = qc.calibrate_logit(1.0, language="zh", priors_payload=mock_priors)
        self.assertFalse(cal_missing["calibrated"])
        self.assertEqual(cal_missing["temperature_T"], 1.0)
        self.assertEqual(cal_missing["temperature_source"], "uncalibrated_missing_model_id")

        # stage4_ablation_scorer: empty 0/15 score table with allow_incomplete=True reports 15 missing cases (NOT 0!)
        tasks_path = STAGE4_DIR / "ablation_tasks.json"
        tasks = json.loads(tasks_path.read_text(encoding="utf-8"))
        empty_sheet = {
            "score_scale": "unit",
            "entries": [
                {
                    "case_id": t["case_id"],
                    "arm0": {"scores": {d: None for d in s4.QUALITY_DIMS}},
                    "arm1": {"scores": {d: None for d in s4.QUALITY_DIMS}},
                    "arm2": {"scores": {d: None for d in s4.QUALITY_DIMS}},
                }
                for t in tasks["cases"]
            ],
        }
        with tempfile.TemporaryDirectory(prefix="v0390-s4-") as td:
            sp = Path(td) / "empty_scores.json"
            sp.write_text(json.dumps(empty_sheet, ensure_ascii=False), encoding="utf-8")
            rep = s4.score_blind_results(tasks_path, sp, allow_incomplete=True)
        self.assertEqual(rep["scored_cases"], 0)
        self.assertEqual(len(rep["missing_case_ids"]), len(tasks["cases"]))
        self.assertEqual(rep["missing_rate"], 1.0)

    # --- Batch 4: CDE Cognitive Core 4 Counterexamples & Multi-Topology Monotonic Eval ---
    def test_06_cde_cognitive_core_four_counterexamples_and_monotonic_pack(self) -> None:
        # 1) Evidence channel rejects hypothesis edge -> unreached node u MUST NOT be selected; inapplicable NEVER leaks
        ev_state = {
            "nodes": [
                {"id": "p", "type": "Problem", "label": "Verified Pain", "epistemic": "T", "activation": 1.0, "token_cost": 80},
                {"id": "u", "type": "Metric", "label": "Unverified Metric", "epistemic": "N", "activation": 0.5, "token_cost": 80},
                {"id": "bad", "type": "Scenario", "label": "Inapplicable Legacy", "epistemic": "T", "context_state": "confirmed_inapplicable", "activation": 0.9, "token_cost": 80},
            ],
            "edges": [
                {"source": "p", "target": "u", "relation": "measured_by", "edge_layer": "hypothesis", "context_state": "confirmed_applicable", "epistemic": "N"},
                {"source": "p", "target": "bad", "relation": "occurs_in_scenario", "edge_layer": "case", "context_state": "confirmed_inapplicable", "epistemic": "F"},
            ],
            "seed_distribution": {"p": 1.0},
        }
        diff_ev = cde.run_cognitive_diffusion(ev_state, {"channel": "evidence", "token_budget": 10000})
        self.assertEqual(diff_ev["selected_nodes"], ["p"])
        self.assertNotIn("u", diff_ev["selected_nodes"])
        self.assertNotIn("bad", diff_ev["selected_nodes"])
        self.assertIn("bad", diff_ev["excluded_inapplicable_nodes"])

        # 2) Affine threshold exact boundary & zero-coeff handling
        self.assertFalse(cde._evaluate_affine_threshold({"coeff": 1, "offset": 0, "target": 10, "grounded_range": [10, 20]})["decision_flip"])
        self.assertFalse(cde._evaluate_affine_threshold({"coeff": 1, "offset": 0, "target": 10, "grounded_range": [10, 10]})["decision_flip"])
        self.assertTrue(cde._evaluate_affine_threshold({"coeff": 1, "offset": 0, "target": 10, "grounded_range": [5, 20]})["decision_flip"])
        self.assertTrue(cde._evaluate_affine_threshold({"coeff": -2, "offset": 20, "target": 0, "grounded_range": [10, 20]})["decision_flip"])
        self.assertFalse(cde._evaluate_affine_threshold({"coeff": -2, "offset": 20, "target": 0, "grounded_range": [11, 20]})["decision_flip"])
        zero_thr = cde._evaluate_affine_threshold({"coeff": 0, "offset": 5, "target": 10, "grounded_range": [0, 100]})
        self.assertIsNotNone(zero_thr)
        self.assertFalse(zero_thr["decision_flip"])

        # 3) Well-founded grounded TMS cycle retraction: p -> a, a <-> b MUST retract to F when p -> F
        cyc_state = {
            "nodes": [
                {"id": "p", "type": "Problem", "label": "Root", "epistemic": "T"},
                {"id": "a", "type": "Opportunity", "label": "A", "epistemic": "T"},
                {"id": "b", "type": "Opportunity", "label": "B", "epistemic": "T"},
            ],
            "justifications": {"a": [["p"], ["b"]], "b": [["a"]]},
        }
        rev_cyc = cde.apply_belief_revision_tms(cyc_state, {"target_node_id": "p", "update_type": "Correction", "polarity": "replace_false"})
        by_id = {x["conclusion_id"]: x["new_epistemic"] for x in rev_cyc["affected_conclusions"]}
        self.assertEqual(by_id["a"], "F")
        self.assertEqual(by_id["b"], "F")

        # When independent external root q (T) supports b, both a and b MUST stay T!
        cyc_grounded = copy.deepcopy(cyc_state)
        cyc_grounded["nodes"].append({"id": "q", "type": "Constraint", "label": "External Truth", "epistemic": "T"})
        cyc_grounded["justifications"]["b"] = [["a"], ["q"]]
        rev_ok = cde.apply_belief_revision_tms(cyc_grounded, {"target_node_id": "p", "update_type": "Correction", "polarity": "replace_false"})
        by_id2 = {x["conclusion_id"]: x["new_epistemic"] for x in rev_ok["affected_conclusions"]}
        self.assertEqual(by_id2["a"], "T")
        self.assertEqual(by_id2["b"], "T")

        # 4) Learning gate rejects string "false" and same-source-doc clones
        bad_str_recs = [
            {"original_case_id": f"c{i}", "source_doc_id": f"doc{i}", "quality_verified": "false", "context_applicable": "false", "outcome_verified": "false"}
            for i in range(6)
        ]
        lg1 = cde.evaluate_learning_gate(bad_str_recs)
        self.assertFalse(lg1["learnable"])
        self.assertEqual(lg1["independent_source_count"], 0)
        clone_recs = [
            {"original_case_id": f"clone-{i}", "source_doc_id": "SAME-DOC-1", "quality_verified": True, "context_applicable": True, "outcome_verified": True}
            for i in range(6)
        ]
        lg2 = cde.evaluate_learning_gate(clone_recs)
        self.assertFalse(lg2["learnable"])
        self.assertEqual(lg2["independent_source_count"], 1)

        # 5) Monotonic M_q packing: raising budget 320 -> 405 -> 520 NEVER turns distortion from 0 to 1
        bench = cde_eval.build_cde_benchmark_cases()
        self.assertGreaterEqual(len({c["topology_family"] for c in bench["cases"]}), 4)
        c0 = bench["cases"][0]
        for b_lim in (320, 405, 520):
            pk = cde.pack_cognitive_packets({"nodes": c0["nodes"]}, token_budget=b_lim)
            self.assertEqual(pk["mandatory_missing_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
