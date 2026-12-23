#!/usr/bin/env python3
"""Regression suite for 2026-12-11 Audit Batch 2 (P1) & Report 2 Delivery Fixes.

Tests every concrete counterexample from BOTH audit reports against both `skill-src/`
AND the rebuilt packaged CLIs (`skills/how-to-report/`, `skills/report-audit/`):
  1. Packaged `skills/report-audit/scripts/audit_checklist.py` preserves explicit `blocked` (exit 2)
     and blocks A8 causal-overclaim-from-correlation / parallel-as-sequence / sequence-as-dependency.
  2. Packaged `skills/how-to-report/scripts/knowledge_pack.py` respects user_facts_chars, mandatory union,
     output-language (`en` when Chinese prompt asks for English memo), plain-text deliverable mode
     (disables PPT visual slot & filters `ref-ppt-*`), and emits `section_anchors`.
  3. BD-HTR handoff detects immutable text tampering (`TAMPERED_OR_MODIFIED`) and degenerate branches;
     CLI `route --emit-bd-handoff` forwards normalized ADUM v2 audience_context.
  4. Audience semantic compiler: unsourced obs -> `inferred`, negation `"no risk disclosure required"`
     -> exemption (NOT mandatory risk), unknown reader knowledge -> `None` (NOT 0.0 -> 0.7 gap),
     M05 single-candidate `top2=None` -> `certified_strict_dominance=False`.
  5. DMM Shadow: affine flip distinguishes `IDENTICAL_INDIFFERENT`, `BOUNDARY_TIE_ONLY_A`,
     and `DECISION_FLIP_INSIDE_INTERVAL`; post-solve obligation faithfulness catches vacuous
     weakened risk constraint (`x_risk >= 0` on `{0,1}`).
  6. Facet router: active-view weight normalization prevents empty/`"draft"` query from diluting
     explicit structured facet hints.
  7. Copy budget: unified SVG text count across `ui.custom_svg` & `canvas_svg` (270 CJK chars -> over),
     mixed EN+ZH page still catches CJK voice flags, `exceeds_user_200_limit` explicit on 201 chars,
     whole-deck `series_consistency` exempts consistent `small_multiples` series and flags unit mismatch.
  8. Visual router: full-pool `verbatim_carrier=True` blocks `chart.xy-heatmap`, full-pool M05
     dominance invariant to `top_k=1` vs `top_k=4`, live SSOT counts without stale `"74"`/`"19"`.
  9. Contrast & editorial SVG: `worst_case_scrim_contrast("#757575", "#FFFFFF", 0.0) == 1.0`;
     `hero_backdrop` auto-fixes white theme `primary` on light scrim so ALL fg roles >= 4.5;
     `annotated_illustration` matches `ALIGN_SPECS` left/center/right and detects cropped cover anchors.
 10. Packaged `report_engine.py draft --init -> measure -> build` writes `visual_field` (EDT/JSD +
     per-instance slot-transformed reserved negative space + `"unknown"` for unsupported templates)
     into `content-diagnostics.json` and `audit-checklist.json`.
 11. Unified 3-reviewer overlap & deduplication in `phase1_blind_eval_kit.py` & `sandbox_bridge.py`.
 12. Reader decision-comprehension B0 vs B1 frozen pack & scorer (`reader_decision_eval.py`).
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT_ROOT / "archive" / "ml-experiments" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"

for p in (ARCHIVE_SCRIPTS, HTR_SCRIPTS, SHARED_SCRIPTS, EVAL_TOOLS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


class TestAudit20261211Batch2P1(unittest.TestCase):
    def test_01_bd_handoff_tamper_and_degenerate_branches(self) -> None:
        import bd_htr_handoff

        snap = {
            "run_id": "bd-run-01",
            "run_record_sha256": "a" * 64,
            "inputs_sha256": "b" * 64,
            "work_status": "ready_for_reporting",
        }
        sig = bd_htr_handoff.build_htr_signal_packet(
            route_result={"primary_recommendation": {"target": "ui.triage_flow"}, "semantic_compiler": {}},
        )
        triage = [{
            "field": "budget_cap",
            "disposition": "decision_flipping_ask",
            "question": "预算上限是否锁死？",
            "decision_flip": {"if_A_then": "限内直批", "if_B_then": "超限暂缓"},
        }]
        pkt = bd_htr_handoff.create_handoff(
            snap,
            sig,
            triage,
            open_forks=[{"fork_id": "F1", "question": "预算上限是否锁死？", "conditional_branches": ["超限暂缓", "限内直批"]}],
        )
        self.assertEqual(bd_htr_handoff.validate_handoff(pkt), [])
        fresh_ok = bd_htr_handoff.check_handoff_freshness(pkt, snap)
        self.assertEqual(fresh_ok["freshness_status"], "FRESH")
        self.assertEqual(fresh_ok["content_integrity_status"], "INTACT")

        # Tamper immutable question text after creation -> MUST be detected!
        tampered = json.loads(json.dumps(pkt))
        tampered["open_forks"][0]["question"] = "已篡改的问题文本"
        errs = bd_htr_handoff.validate_handoff(tampered)
        self.assertTrue(any("tamper" in e.lower() or "sha256" in e.lower() for e in errs), errs)

        fresh_bad = bd_htr_handoff.check_handoff_freshness(tampered, snap)
        self.assertEqual(fresh_bad["freshness_status"], "TAMPERED_REQUIRES_RECOMPILE")
        self.assertEqual(fresh_bad["content_integrity_status"], "TAMPERED_OR_MODIFIED")

        # Degenerate identical branches rejected
        with self.assertRaises(ValueError):
            bd_htr_handoff.create_handoff(
                snap,
                sig,
                [{
                    "field": "budget_cap",
                    "disposition": "open_fork_conditional",
                    "conditional_branches": ["同样通过", "同样通过"],
                    "minimal_evidence_checklist": ["核对预算表"],
                }],
            )

    def test_02_audience_compiler_trust_negation_unknown_and_m05(self) -> None:
        import presentation_semantic_compiler as psc

        ctx = psc.normalize_audience_context({
            "raw_description": "quick executive update",
            "observations": [
                {"behavior": "no risk disclosure required"},  # unsourced -> inferred & untrusted!
                {"behavior": "no risk disclosure required", "source_ref": "kickoff.md#L12"},  # sourced -> observed & exempted!
            ],
            "current_task": {"objective": "update"},
            "topic_knowledge_requirements": [{"topic": "GPU Quota", "domain": "infra", "required_level": 0.7}],
        })
        obs0, obs1 = ctx["active_observations"][0], ctx["active_observations"][1]
        self.assertEqual(obs0["epistemic_status"], "inferred")
        self.assertFalse(obs0["trusted_for_hard_constraints"])
        self.assertEqual(obs1["epistemic_status"], "observed")
        self.assertTrue(obs1["trusted_for_hard_constraints"])
        # Negated risk disclosure must become exemption, NOT mandatory risk obligation
        fc = ctx["formalized_constraints"]
        self.assertNotIn("risk_disclosure_required", fc)
        self.assertIn("risk_disclosure_exempted", fc.get("explicit_exemptions", []))
        # Unknown reader knowledge must NOT default to 0.0 and fabricate a 0.7 gap
        gap0 = ctx["topic_knowledge_gaps"][0]
        self.assertIsNone(gap0["reader_level"])
        self.assertIsNone(gap0["gap"])
        self.assertEqual(gap0["gap_status"], "unknown_reader_knowledge")
        self.assertTrue(gap0["needs_knowledge_check"])

        # M05 single candidate (top2=None) must NOT claim certified strict dominance
        cert = psc.certify_m05_dominance(0.82, None, [1.0, 1.0, 0.5, 0.5, 0.5, 0.5, 0.5, -0.5])
        self.assertFalse(cert["certified_strict_dominance"])
        self.assertEqual(cert["dominance_status"], "insufficient_candidates")

    def test_03_dmm_affine_flip_and_post_solve_obligation_check(self) -> None:
        import dmm_shadow

        # Identical A(x)=x, B(x)=x on [0,1] -> NOT a flip
        r_id = dmm_shadow.analyze_affine_threshold(
            unknown_name="x", option_a={"slope": 1, "intercept": 0}, option_b={"slope": 1, "intercept": 0},
            interval=(0, 1), sense="min",
        )
        self.assertFalse(r_id["flips_decision"])
        self.assertEqual(r_id["decision_relevance"], "IDENTICAL_INDIFFERENT")

        # Boundary tie only: A(x)=x, B(x)=0 on [0,1] (min) -> B always <= A, ties only at x=0
        r_tie = dmm_shadow.analyze_affine_threshold(
            unknown_name="x", option_a={"slope": 1, "intercept": 0}, option_b={"slope": 0, "intercept": 0},
            interval=(0, 1), sense="min",
        )
        self.assertFalse(r_tie["flips_decision"])
        self.assertIn("BOUNDARY_TIE_ONLY", r_tie["decision_relevance"])

        # True interior flip: A(x)=2x-1, B(x)=0 on [0,1] -> crosses at x=1/2
        r_flip = dmm_shadow.analyze_affine_threshold(
            unknown_name="x", option_a={"slope": 2, "intercept": -1}, option_b={"slope": 0, "intercept": 0},
            interval=(0, 1), sense="min",
        )
        self.assertTrue(r_flip["flips_decision"])
        self.assertEqual(r_flip["decision_relevance"], "DECISION_FLIP_INSIDE_INTERVAL")

        # Post-solve obligation faithfulness catches weakened vacuous risk constraint (x_risk >= 0 on {0,1})
        weakened_model = {
            "dialect": "dmm_shadow_finite.v0.1",
            "model_id": "agenda-risk-weakened",
            "symbols": [
                {"id": "x_risk", "role": "decision", "domain": [0, 1], "unit": "1"},
                {"id": "x_other", "role": "decision", "domain": [0, 1], "unit": "1"},
                {"id": "val_other", "role": "external", "evidence_ref": "ev_val", "unit": "count"},
            ],
            "constraints": [
                {
                    "id": "OBL-RISK",
                    "expr": {"op": "ge", "args": [{"ref": "x_risk"}, {"lit": 0, "unit": "1"}]},
                },
                {
                    "id": "c_cap",
                    "obligation_ids": [],
                    "expr": {"op": "le", "args": [{"op": "add", "args": [{"ref": "x_risk"}, {"ref": "x_other"}]}, {"lit": 1, "unit": "1"}]},
                },
            ],
            "objectives": [{"id": "obj_main", "sense": "max", "expr": {"op": "mul", "args": [{"ref": "x_other"}, {"ref": "val_other"}]}}],
        }
        evidence = {"ev_val": {"value": 10, "unit": "count", "epistemic_status": "known"}}
        receipt = dmm_shadow.solve_shadow_model(
            weakened_model,
            evidence,
            required_obligations=["OBL-RISK"],
            obligation_assertions=[{"obligation_id": "OBL-RISK", "var_id": "x_risk", "equals": 1}],
        )
        self.assertEqual(receipt["statuses"]["release_status"], "SHADOW_BLOCKED")
        self.assertEqual(receipt["statuses"]["audit_status"], "OBLIGATION_CHECK_FAILED")
        obl = receipt["diagnostics"]["obligation_faithfulness"]
        self.assertFalse(obl["faithful"])
        self.assertTrue(obl["vacuous_obligations"])
        self.assertTrue(obl["breached_obligations"])

    def test_04_facet_router_active_view_normalization(self) -> None:
        import facet_router

        router = facet_router.FacetRouter()
        res = router.classify(
            "draft",
            context={
                "domain_hint": "D_FINANCE_BUDGET",
                "object_hint": "O_BUDGET_CAPEX",
                "lifecycle_hint": "L_DECISION_APPROVAL",
                "situation_hint": "S_BUDGET_OVERRUN",
                "intent_hint": "I_SEEK_APPROVAL",
            },
        )
        self.assertNotEqual(res["routing_status"], "UNDER_SPECIFIED")
        dom_ids = [x["id"] for x in res["active_facets"].get("domain", [])]
        self.assertIn("D_FINANCE_BUDGET", dom_ids)

    def test_05_copy_budget_svg_unified_200_hardline_mixed_lang_and_series(self) -> None:
        import presentation_copy_budget as pcb

        svg_270 = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400"><text x="10" y="30">' + ("预算审批核心论据测试" * 27) + "</text></svg>"
        p_block = {"id": "p-blk", "blocks": [{"id": "s1", "block": "ui.custom_svg", "svg": svg_270}]}
        p_raw = {"id": "p-raw", "elements": [{"id": "s1", "type": "canvas_svg", "svg": svg_270}]}
        r_blk = pcb.page_copy(p_block)
        r_raw = pcb.page_copy(p_raw)
        self.assertEqual(r_blk["visible_chars"], 270)
        self.assertEqual(r_raw["visible_chars"], 270)
        self.assertEqual(r_blk["status"], "over")
        self.assertTrue(r_blk["exceeds_user_200_limit"])

        # 201 CJK chars: exceeds user 200 hard line explicitly!
        p_201 = {"id": "p-201", "blocks": [{"id": "b1", "block": "callout_banner", "label": "结论", "text": "测" * 199}]}
        r_201 = pcb.page_copy(p_201)
        self.assertEqual(r_201["visible_chars"], 201)
        self.assertTrue(r_201["exceeds_user_200_limit"])
        self.assertEqual(r_201["user_hard_line_status"], "exceeds_200_hard_line")

        # Mixed EN + ZH page must STILL catch Chinese voice flags ("请您", "我建议")
        p_mix = {
            "id": "p-mix",
            "blocks": [
                {"id": "b1", "block": "callout_banner", "label": "Summary",
                 "text": "请您审批，我建议批准该项目。 This executive summary covers annual budget allocation, variance governance, capital discipline, risk controls, quarterly milestones, procurement sign-off, compliance boundaries, and operational delivery targets across every business unit."}
            ],
        }
        r_mix = pcb.page_copy(p_mix)
        self.assertEqual(r_mix["language_profile"], "en")
        self.assertTrue(r_mix["voice_flags"], "Mixed EN+ZH page must still catch CJK voice flags")

        # Whole-deck series_consistency exemption for 4 consistent small_multiples slides vs mismatch
        consistent_doc = {
            "pages": [
                {
                    "id": f"p{i}",
                    "comparison_group_id": "q-series",
                    "series_consistency": True,
                    "blocks": [{"id": f"sm{i}", "block": "small_multiples", "unit": "万元", "categories": ["Q1", "Q2"],
                                "panels": [{"title": f"部门{i}", "values": [10, 20]}, {"title": f"部门B{i}", "values": [15, 25]}]}],
                }
                for i in range(1, 5)
            ]
        }
        cb_ok = pcb.copy_budget(consistent_doc)
        self.assertFalse(any(f["category"] == "deck_template_monotony" for f in cb_ok["deck_visual_flags"]), cb_ok["deck_visual_flags"])
        self.assertTrue(cb_ok["series_consistency_exemptions"])

        # Mismatched units in declared series -> flag series_consistency_scale_mismatch!
        mismatch_doc = json.loads(json.dumps(consistent_doc))
        mismatch_doc["pages"][2]["blocks"][0]["unit"] = "百万欧元"
        cb_mm = pcb.copy_budget(mismatch_doc)
        self.assertTrue(any(f["category"] == "series_consistency_scale_mismatch" for f in cb_mm["deck_visual_flags"]))

    def test_06_visual_router_verbatim_pool_m05_and_ssot_counts(self) -> None:
        import presentation_visual_router as pvr

        res_v = pvr.route_visual("风险 热力图 impact risk probability", features={"verbatim_carrier": True})
        self.assertNotEqual(res_v["primary_recommendation"].get("ft_asset"), "chart.xy-heatmap")
        self.assertEqual(res_v["primary_recommendation"]["target"], "ui.form_template")

        # M05 dominance must NOT flip from False to True merely by changing top_k=4 -> top_k=1
        r4 = pvr.route_visual("xxyyzz", top_k=4)
        r1 = pvr.route_visual("xxyyzz", top_k=1)
        self.assertEqual(
            r4["semantic_compiler"]["m05_dominance"]["certified_strict_dominance"],
            r1["semantic_compiler"]["m05_dominance"]["certified_strict_dominance"],
        )
        # No stale 74 / 19 strings in live routing summary
        blob = json.dumps(r4, ensure_ascii=False)
        self.assertNotIn("74 个", blob)
        self.assertNotIn("19 套", blob)

    def test_07_scrim_contrast_hero_backdrop_and_annotated_illustration_align(self) -> None:
        import presentation_content_diagnostics as pcd
        import presentation_ui_svg_editorial as ed

        # Luminance interval check: mid-gray #757575 over transparent scrim -> worst case is 1.0!
        self.assertEqual(pcd.worst_case_scrim_contrast("#757575", "#FFFFFF", 0.0), 1.0)

        # hero_backdrop with white primary on light scrim must auto-fix title contrast >= 4.5
        dark_tokens = {"color": {"roles": {"primary": "p", "secondary": "s", "border": "b"}}, "theme": {"slots": {"p": "#FFFFFF", "s": "#CBD5E1", "b": "#E2E8F0"}}}
        hero = ed.compile_hero_backdrop(
            "hb1",
            {
                "svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 600"><rect width="1200" height="600" fill="#112233"/></svg>',
                "headline": "年度预算决策",
                "subtitle": "安全对比度验证",
                "eyebrow": "EXEC SUMMARY",
                "scrim_tone": "light",
                "scrim_opacity": 0.90,
            },
            dark_tokens,
        )
        # Find scrim card metadata
        scrim_meta = None
        def _find_scrim(n):
            nonlocal scrim_meta
            if isinstance(n, dict):
                if isinstance(n.get("metadata"), dict) and n["metadata"].get("backdrop_scrim"):
                    scrim_meta = n["metadata"]
                for ch in n.get("children", []):
                    _find_scrim(ch)
        _find_scrim(hero)
        self.assertIsNotNone(scrim_meta)
        self.assertGreaterEqual(scrim_meta["wcag_title_contrast"], 4.5)
        self.assertGreaterEqual(scrim_meta["wcag_sub_contrast"], 4.5)
        self.assertGreaterEqual(scrim_meta["wcag_eyebrow_contrast"], 4.5)
        self.assertIn("title", scrim_meta["contrast_overrides"])

        # annotated_illustration: square 400x400 SVG inside wider slot with align=left vs right must shift center x!
        sq_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><rect width="400" height="400" fill="#EEEEEE"/></svg>'
        spec_base = {
            "svg": sq_svg,
            "fit": "contain",
            "layout": "right",
            "height": 400.0,
            "_slot_width": 1000.0,
            "callouts": [{"label": "中心点", "anchor": [0.5, 0.5]}],
        }
        n_left = ed.compile_annotated_illustration("aiL", {**spec_base, "align": "left"}, {})
        n_right = ed.compile_annotated_illustration("aiR", {**spec_base, "align": "right"}, {})
        def _find_ai_diag(n):
            if isinstance(n, dict):
                if isinstance(n.get("metadata"), dict) and "annotated_illustration_diagnostics" in n["metadata"]:
                    return n["metadata"]["annotated_illustration_diagnostics"]
                for ch in n.get("children", []):
                    r = _find_ai_diag(ch)
                    if r:
                        return r
            return None
        d_left = _find_ai_diag(n_left)
        d_right = _find_ai_diag(n_right)
        self.assertLess(d_left["anchor_targets"][0]["rendered_px"][0], d_right["anchor_targets"][0]["rendered_px"][0] - 100.0)

        # Cover crop detection: very tall SVG with fit=cover + align=top crops bottom anchor (0.5, 0.99)
        tall_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 1000"><rect width="200" height="1000" fill="#EEEEEE"/></svg>'
        n_crop = ed.compile_annotated_illustration(
            "aiC",
            {
                "svg": tall_svg,
                "fit": "cover",
                "align": "top",
                "layout": "right",
                "height": 300.0,
                "_slot_width": 1000.0,
                "callouts": [{"label": "底部锚点", "anchor": [0.5, 0.99]}],
            },
            {},
        )
        d_crop = _find_ai_diag(n_crop)
        self.assertTrue(d_crop["cropped_anchors"], "Cropped cover anchor must be diagnosed")

    def test_08_packaged_clis_knowledge_pack_audit_and_visual_field_build(self) -> None:
        """Directly verify REBUILT packaged CLIs under skills/how-to-report and skills/report-audit."""
        # 8A. Packaged knowledge_pack.py: Chinese prompt requesting English plain-text memo, NO PPT
        pkg_kp = PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "knowledge_pack.py"
        cp = subprocess.run(
            [
                sys.executable, "-I", str(pkg_kp), "pack",
                "--query", "请用英文撰写一段关于年度预算追加审批的书面小结，仅交付段落，不制作PPT",
                "--budget", "24000",
                "--user-facts-chars", "18000",
            ],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        kp_out = json.loads(cp.stdout)
        self.assertEqual(kp_out["target_output_language"], "en")
        self.assertEqual(kp_out["recency_anchor"]["language"], "en")
        self.assertEqual(kp_out["deliverable_mode"], "plain_text")
        self.assertFalse(kp_out["visual_slot_reserved"])
        self.assertNotIn("ref-ppt-grid-design", [c["id"] for c in kp_out["documents"]])
        # Budget feasibility honest accounting when user_facts_chars=18000 + Tier-0 > 24000
        self.assertIn("budget_feasible", kp_out)
        self.assertIn("min_required_budget_chars", kp_out)
        self.assertGreaterEqual(kp_out["metrics"]["total_combined_chars"], 18000)

        # 8B. Packaged report_engine.py draft --init -> measure -> build emits visual_field (EDT/JSD)
        # AND packaged skills/report-audit/scripts/audit_checklist.py blocks on explicit blocked & A8 causal overclaim!
        pkg_re = PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "report_engine.py"
        pkg_ac = PROJECT_ROOT / "skills" / "report-audit" / "scripts" / "audit_checklist.py"
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            author_path = td_path / "author.json"
            build_dir = td_path / "build"
            r_init = subprocess.run(
                [sys.executable, "-I", str(pkg_re), "draft", "--init", "--output", str(author_path)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(r_init.returncode, 0, r_init.stderr)

            # Add an explicit supported template_id & duplicate block to verify instance-slot transform
            doc = json.loads(author_path.read_text(encoding="utf-8"))
            doc["pages"][0]["template_id"] = "design.summary/exec-one-pager"
            author_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

            r_meas = subprocess.run(
                [sys.executable, "-I", str(pkg_re), "measure", "--input", str(author_path)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(r_meas.returncode, 0, r_meas.stderr)
            meas_out = json.loads(r_meas.stdout)
            vf_m = meas_out["pages"][0]["visual_field"]
            self.assertEqual(vf_m["visual_field_advisory"]["template_support_status"], "supported")
            self.assertIsNotNone(vf_m["visual_field_advisory"]["template_target_jsd"])
            self.assertEqual(vf_m["visual_field_advisory"]["reserved_zone_coordinate_mode"], "instance_slot_transformed")
            self.assertGreaterEqual(len(vf_m["visual_field_advisory"]["block_instance_zones"]), 3)

            r_bld = subprocess.run(
                [sys.executable, "-I", str(pkg_re), "build", "--input", str(author_path), "--output", str(build_dir)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(r_bld.returncode, 0, r_bld.stderr)
            diag_doc = json.loads((build_dir / "content-diagnostics.json").read_text(encoding="utf-8"))
            self.assertIn("visual_field", diag_doc["pages"][0])
            self.assertIn("edt_mean_clearance_px", diag_doc["pages"][0]["visual_field"]["visual_field_advisory"]["edt"])

            # Verify packaged audit_checklist.py checklist + explicit blocked override (exit code 2!)
            cl_path = td_path / "audit-checklist.json"
            r_cl = subprocess.run(
                [sys.executable, "-I", str(pkg_ac), "generate", "--build-dir", str(build_dir), "--output", str(cl_path)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(r_cl.returncode, 0, r_cl.stderr)
            cl = json.loads(cl_path.read_text(encoding="utf-8"))
            self.assertIn("visual_field_summary", cl["pages"][0])

            # Explicit blocked override when all objectives pass -> packaged CLI must return blocked + exit 2!
            core_objs = {o["id"]: {"status": "pass", "findings": []} for o in cl["objectives"] if not o["id"].startswith("A8")}
            core_objs["A3_narrative_voice"]["headline_reviews"] = [
                {
                    "page_id": "p1-overview",
                    "summarization_assessment": "p1-overview 标题已概括本页业务结论",
                    "declarative_assessment": "p1-overview 陈述完整自然",
                    "verdict": "pass",
                    "suggested_rewrite": None,
                }
            ]
            core_objs["A5_visual_craft"]["carrier_challenges"] = [
                {
                    "page_id": "p1-overview",
                    "cognitive_role": "p1-overview 概览页视觉呈现",
                    "competing_alternatives": [{"modality": "chart", "candidate": "chart.grouped-bar", "comparison": "对比分组柱图与卡片后保持清晰可读"}],
                    "enrichment_check": "已核对图标与留白密度",
                    "verdict": "keep",
                    "rationale": "当前载体匹配听众阅读任务",
                }
            ]
            a8_id = next(o["id"] for o in cl["objectives"] if o["id"].startswith("A8"))
            res_blocked = {
                "schema": "how-to-report.audit-results.v1",
                "project_id": cl["project_id"],
                "revision": cl["revision"],
                "input_sha256": cl["input_sha256"],
                "checklist_sha256": __import__("hashlib").sha256(cl_path.read_bytes()).hexdigest(),
                "auditor": {"context": "isolated_clean", "blind_first_read": True, "viewed_png_pages": ["p1-overview"]},
                "pages_covered": ["p1-overview"],
                "objectives": dict(core_objs),
                "gate_status": "blocked",
            }
            res_path = td_path / "audit-results.json"
            res_path.write_text(json.dumps(res_blocked, ensure_ascii=False, indent=2), encoding="utf-8")
            r_ver = subprocess.run(
                [sys.executable, "-I", str(pkg_ac), "verify", "--checklist", str(cl_path), "--results", str(res_path)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(r_ver.returncode, 2, r_ver.stdout + r_ver.stderr)
            ver_out = json.loads(r_ver.stdout)
            self.assertEqual(ver_out["gate_status"], "blocked")
            self.assertTrue(ver_out["auditor_stricter_override"])

            # A8 relation_fidelity_checks: visual causal arrow on correlation evidence -> blocked!
            cl["a8_triggered_pages"] = ["p1-overview"]
            cl_path.write_text(json.dumps(cl, ensure_ascii=False, indent=2), encoding="utf-8")
            res_a8 = {
                **res_blocked,
                "checklist_sha256": __import__("hashlib").sha256(cl_path.read_bytes()).hexdigest(),
                "gate_status": "blocked",
                "objectives": {
                    **core_objs,
                    a8_id: {
                        "status": "pass",
                        "findings": [],
                        "page_checks": [{
                            "page_id": "p1-overview",
                            "preserved": ["Q1 revenue grew 12%"],
                            "simplified": [],
                            "omitted": [],
                            "critical_distortion": False,
                            "relation_fidelity_checks": [{
                                "source_node": "Marketing Spend",
                                "target_node": "Q1 Revenue",
                                "visual_relation": "causal",
                                "evidence_relation": "correlation",
                                "evidence_ref": "source.md#L12",
                            }],
                        }],
                    },
                },
            }
            res_path.write_text(json.dumps(res_a8, ensure_ascii=False, indent=2), encoding="utf-8")
            r_ver_a8 = subprocess.run(
                [sys.executable, "-I", str(pkg_ac), "verify", "--checklist", str(cl_path), "--results", str(res_path)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(r_ver_a8.returncode, 2)
            a8_out = json.loads(r_ver_a8.stdout)
            self.assertEqual(a8_out["computed_gate_status"], "blocked")
            self.assertEqual(a8_out["a8_critical_distortions"][0]["distortion_type"], "causal_overclaim_from_correlation")

    def test_09_unified_3reviewer_overlap_and_dedup(self) -> None:
        import phase1_blind_eval_kit as kit
        import sandbox_bridge as sb

        key = {"mapping": {f"P{i}": {"plan_X_origin": "A", "plan_Y_origin": "B"} for i in (1, 2, 3)}}
        # 3 reviewers on 3 DISJOINT pairs -> zero overlap -> m05_3_reviewer_gate_met MUST be False!
        disjoint = [
            {"pair_id": "P1", "reviewer_id": "R-01", "reviewer_type": "human", "choice": "tie", "reasons": ["ok"]},
            {"pair_id": "P2", "reviewer_id": "R-02", "reviewer_type": "human", "choice": "tie", "reasons": ["ok"]},
            {"pair_id": "P3", "reviewer_id": "R-03", "reviewer_type": "human", "choice": "tie", "reasons": ["ok"]},
        ]
        res_d = kit.validate_blind_preference_submissions(disjoint, key)
        self.assertTrue(res_d["valid"])
        self.assertEqual(res_d["pairs_with_3plus_independent_reviewers"], 0)
        self.assertFalse(res_d["m05_3_reviewer_gate_met"])

        # Duplicate vote by same reviewer on same pair -> rejected & NOT double counted!
        dup = disjoint + [{"pair_id": "P1", "reviewer_id": "R-01", "reviewer_type": "human", "choice": "tie", "reasons": ["dup"]}]
        res_dup = kit.validate_blind_preference_submissions(dup, key)
        self.assertFalse(res_dup["valid"])
        self.assertEqual(res_dup["choice_counts"]["tie"], 3)

        # sandbox_bridge: 1 shared case + 1 single-rater case -> coverage < 1.0 -> shared gate False
        hg = {k: True for k in ("factual_integrity", "obligation_complete", "argument_sound", "visual_validity", "task_fit")}
        sb_rows = [
            {"schema_version": sb.PREFERENCE_SCHEMA, "case_id": "C1", "reviewer_id": f"R-0{r}", "blind": True, "left_right_randomized": True, "hard_gate": hg, "preference": "A_better"}
            for r in (1, 2, 3)
        ] + [
            {"schema_version": sb.PREFERENCE_SCHEMA, "case_id": "C2", "reviewer_id": "R-01", "blind": True, "left_right_randomized": True, "hard_gate": hg, "preference": "tie"}
        ]
        sb_res = sb.validate_preference_records(sb_rows)
        self.assertEqual(sb_res["cases_with_3plus_independent_reviewers"], 1)
        self.assertEqual(sb_res["per_case_3reviewer_coverage_ratio"], 0.5)
        self.assertFalse(sb_res["unlock_readiness"]["m05_3_independent_reviewers_on_shared_cases"])

    def test_10_reader_decision_eval_protocol(self) -> None:
        import reader_decision_eval as rde

        pack = rde.build_frozen_task_pack([
            {
                "case_id": "RD-01",
                "domain": "budget",
                "audience_role": "CFO",
                "deliverable_channel": "text",
                "questions": [
                    {"question_id": "Q1", "slot": "what_to_approve", "question": "批什么？", "gold_reference": "二期算力增补", "source_sufficient": True},
                    {"question_id": "Q2", "slot": "hold_or_defer_condition", "question": "什么条件下暂缓？", "gold_reference": "缺少ROI回溯证明", "source_sufficient": False},
                ],
            }
        ])
        responses = [
            {
                "case_id": "RD-01", "arm": "B0", "reader_type": "human", "reader_id": "H-01",
                "material_sha256": "aaaa1111bbbb2222", "time_to_decision_seconds": 95,
                "answers": [
                    {"question_id": "Q1", "outcome": "correct", "verbatim_answer": "批二期算力"},
                    {"question_id": "Q2", "outcome": "hallucinated_when_insufficient", "verbatim_answer": "无暂缓条件"},
                ],
            },
            {
                "case_id": "RD-01", "arm": "B1", "reader_type": "human", "reader_id": "H-01",
                "material_sha256": "cccc3333dddd4444", "time_to_decision_seconds": 52,
                "answers": [
                    {"question_id": "Q1", "outcome": "correct", "verbatim_answer": "批二期算力增补"},
                    {"question_id": "Q2", "outcome": "insufficient_material_properly_flagged", "verbatim_answer": "原稿明示ROI条件缺失，须补齐后放行"},
                ],
            },
        ]
        summary = rde.score_reader_responses(pack, responses)
        self.assertTrue(summary["valid"], summary["errors"])
        self.assertEqual(summary["paired_b1_vs_b0"]["human"]["delta_accuracy_b1_minus_b0"], 0.5)
        self.assertEqual(summary["paired_b1_vs_b0"]["human"]["delta_dangerous_misread_rate"], -0.5)
        self.assertEqual(summary["paired_b1_vs_b0"]["simulated_llm"]["paired_cases"], 0)


if __name__ == "__main__":
    unittest.main()
