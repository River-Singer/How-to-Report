#!/usr/bin/env python3
"""Unit & integration tests for Stage 2:
- AKR-01 declarative 5D facet registry (57 facets + all 84 SC-01-01..SC-16-04 scenarios)
- AKR-01 multi-view 5-state facet router & rejection engine (`facet_router.py`)
- Cryptographically verified GCP empirical priors hot-plug & Level-1 Hard Fallback
- `knowledge_pack.py` multilingual facet coverage + sparse synergy + OOS lean protection
- `audit_checklist.py` Stage 1 empirical checks & lightweight 1-line ASR garble advisory
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
FACET_REGISTRY_PATH = PROJECT_ROOT / "skill-src" / "shared" / "references" / "facet-registry.json"
PRIORS_PATH = PROJECT_ROOT / "skill-src" / "shared" / "references" / "priors" / "stage1_empirical_priors.v1.json"
SCENARIO_MAP_MD = PROJECT_ROOT / "skill-src" / "shared" / "knowledge" / "business-discovery" / "scenarios" / "enterprise-reporting-map.md"

if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

import audit_checklist  # noqa: E402
import facet_router  # noqa: E402
from knowledge_pack import KnowledgeIndex  # noqa: E402


class TestFacetRegistryAndRouter(unittest.TestCase):
    def test_registry_valid_and_covers_all_84_scenarios_from_map_md(self) -> None:
        reg = json.loads(FACET_REGISTRY_PATH.read_text(encoding="utf-8"))
        summary = facet_router.validate_registry(reg)
        self.assertTrue(summary["valid"])
        self.assertEqual(summary["total_facets"], 57)
        self.assertEqual(summary["scenario_count"], 84)

        md_text = SCENARIO_MAP_MD.read_text(encoding="utf-8")
        md_ids = sorted(set(re.findall(r"`(SC-\d{2}-\d{2})`", md_text)))
        reg_ids = sorted(sc["id"] for sc in reg["scenarios"])
        self.assertEqual(md_ids, reg_ids, "facet-registry.json must stay 1:1 synchronized with enterprise-reporting-map.md")

    def test_router_out_of_scope_fallback(self) -> None:
        router = facet_router.FacetRouter(use_priors=False)
        res = router.classify("请帮我写一首关于秋天的五言绝句诗歌和番茄炒蛋菜谱")
        self.assertEqual(res["scope"], "OUT_OF_SCOPE")
        self.assertEqual(res["routing_status"], "OUT_OF_SCOPE_FALLBACK")
        self.assertEqual(res["selected_scenarios"], [])
        self.assertTrue(res["out_of_scope_signals_matched"])

    def test_router_under_specified(self) -> None:
        router = facet_router.FacetRouter(use_priors=False)
        res = router.classify("准备一下周三的材料")
        self.assertIn(res["routing_status"], {"UNDER_SPECIFIED", "OUT_OF_SCOPE_FALLBACK"})
        self.assertTrue(len(res["missing_facets"]) >= 4)

    def test_router_ambiguous_skos_conflict(self) -> None:
        router = facet_router.FacetRouter(use_priors=False)
        # Combines mutually incompatible lifecycle facets (initiation approval vs decommissioning/retirement)
        res = router.classify("新项目立项启动授权申请与旧系统全面退役停止退出交接")
        self.assertEqual(res["routing_status"], "AMBIGUOUS_NEED_CLARIFY")
        self.assertTrue(res["conflict_pairs"])

    def test_router_confident_or_composite_and_multiview_fusion(self) -> None:
        router = facet_router.FacetRouter(use_priors=False)
        res = router.classify(
            "年度预算超支差异分析与追加额度审批申请",
            evidence_snippets=[
                "Q3实际OPEX较预算超支18%，主要源于云算力扩容。",
                "财务要求附带ROI测算与成本压降替代方案。",
            ],
            context={"audience_role": "CFO", "goal": "approval"},
        )
        self.assertEqual(res["scope"], "IN_SCOPE")
        self.assertIn(res["routing_status"], {"CONFIDENT_SINGLE", "MULTI_LABEL_COMPOSITE"})
        self.assertIn("D_FINANCE_BUDGET", res["active_facet_ids"])
        self.assertIn("O_BUDGET_FUNDS", res["active_facet_ids"])
        self.assertIn("I_APPROVE_DECIDE", res["active_facet_ids"])
        self.assertEqual(res["views_used"]["view_b_evidence_chunks"], 2)
        self.assertTrue(res["views_used"]["view_c_context"])

    def test_tampered_or_missing_priors_trigger_level1_hard_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # 1. Missing file -> clean fallback
            missing = Path(td) / "nonexistent.json"
            payload, st = facet_router.load_verified_priors(missing, allow_auto_discover=False)
            self.assertIsNone(payload)
            self.assertFalse(st["priors_loaded"])
            self.assertEqual(st["fallback_mode"], "deterministic_baseline")

            # 2. Tampered SHA -> clean fallback (never crashes!)
            bad = Path(td) / "tampered.json"
            bad.write_text(json.dumps({
                "schema_version": facet_router.PRIORS_SCHEMA,
                "payload_sha256": "0" * 64,
                "payload": {"facet_thresholds": {"D_FINANCE_BUDGET": 0.99}},
            }), encoding="utf-8")
            payload2, st2 = facet_router.load_verified_priors(bad, allow_auto_discover=False)
            self.assertIsNone(payload2)
            self.assertEqual(st2["reason"], "payload_sha256_mismatch_tampered")
            self.assertEqual(st2["fallback_mode"], "deterministic_baseline")

            # Router & KnowledgeIndex must still run cleanly on tampered priors
            router = facet_router.FacetRouter(priors_path=bad, use_priors=True)
            self.assertFalse(router.prior_status["priors_loaded"])
            r_out = router.classify("供应商单一来源采购例外审批")
            self.assertEqual(r_out["scope"], "IN_SCOPE")

            kidx = KnowledgeIndex(scope="all")
            p_out = kidx.pack("预算审批与ROI汇报", budget_chars=24000, priors_path=bad, include_bodies=False)
            self.assertFalse(p_out["prior_status"]["priors_loaded"])
            self.assertEqual(p_out["prior_status"]["fallback_mode"], "deterministic_baseline")
            self.assertIn("workflow", p_out["mandatory_ids"])


class TestKnowledgePackStage2Priors(unittest.TestCase):
    def test_oos_query_keeps_pack_lean_at_tier0(self) -> None:
        kidx = KnowledgeIndex(scope="all")
        out = kidx.pack("write a short poem and cooking recipe", budget_chars=24000, include_bodies=False)
        self.assertEqual(out["facet_routing"]["routing_status"], "OUT_OF_SCOPE_FALLBACK")
        self.assertEqual(out["selected_optional"], [])
        self.assertTrue(len(out["mandatory_ids"]) >= 2)

    def test_verified_gcp_priors_bridge_english_query_to_chinese_mds(self) -> None:
        if not PRIORS_PATH.is_file():
            self.skipTest("GCP Stage 1 empirical priors JSON not generated yet")
        payload, st = facet_router.load_verified_priors(PRIORS_PATH, allow_auto_discover=False)
        self.assertTrue(st["priors_loaded"], f"Priors failed verification: {st}")
        self.assertIsNotNone(payload)
        self.assertGreater(len(payload.get("doc_facet_coverage", {})), 100)

        kidx = KnowledgeIndex(scope="all")
        en_query = "Annual CAPEX budget overrun root cause diagnosis and approval decision for CFO"
        pack_lex = kidx.pack(en_query, budget_chars=24000, max_items=5, include_bodies=False, use_priors=False)
        pack_sem = kidx.pack(en_query, budget_chars=24000, max_items=5, include_bodies=False, use_priors=True)

        self.assertFalse(pack_lex["prior_status"]["priors_loaded"])
        self.assertTrue(pack_sem["prior_status"]["priors_loaded"])
        self.assertGreater(len(pack_sem["selected_optional"]), 0)
        # Semantic facet coverage lifts total coverage score on cross-lingual English query
        self.assertGreater(pack_sem["metrics"]["coverage_score"], pack_lex["metrics"]["coverage_score"])
        self.assertTrue(pack_sem["empirical_advisories"])

    def test_zh_meeting_query_surfaces_vcsum_empirical_advisory(self) -> None:
        if not PRIORS_PATH.is_file():
            self.skipTest("GCP Stage 1 empirical priors JSON not generated yet")
        kidx = KnowledgeIndex(scope="all")
        out = kidx.pack("项目例会周报状态同步汇报", budget_chars=24000, include_bodies=False, use_priors=True)
        self.assertTrue(out["prior_status"]["priors_loaded"])
        self.assertTrue(any("VCSum" in msg for msg in out["empirical_advisories"]))


class TestAuditChecklistEmpiricalChecks(unittest.TestCase):
    def test_empirical_quality_checks_and_lightweight_asr_advisory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "inputs").mkdir()
            author = {
                "pages": [
                    {
                        "id": "p01_cover",
                        "intent": "cover",
                        "title": "季度复盘汇报",
                    },
                    {
                        "id": "p02_advice_no_num",
                        "intent": "content",
                        "title": "下阶段工作安排与建议",
                        "body": "建议各部门全面推进流程优化，加强跨团队协同落实，持续完善治理机制并确保按期推进相关事项。",
                    },
                    {
                        "id": "p03_garble",
                        "intent": "content",
                        "title": "访谈纪要摘录",
                        "body": "供应商反馈交付周期需 15 天，但原文出现乱码 \ufffd 那个那个 需要核对。",
                    },
                ]
            }
            receipt = {
                "project_id": "stage2-empirical-test",
                "revision": 1,
                "input_sha256": "a" * 64,
                "pages": [
                    {"id": "p01_cover", "svg": "01_cover.svg", "ui_blocks": {}, "chart_assets": {}},
                    {"id": "p02_advice_no_num", "svg": "02_advice.svg", "ui_blocks": {}, "chart_assets": {}},
                    {"id": "p03_garble", "svg": "03_garble.svg", "ui_blocks": {}, "chart_assets": {}},
                ],
            }
            (root / "engine-receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
            (root / "inputs" / "presentation.project.json").write_text(
                json.dumps(author, ensure_ascii=False), encoding="utf-8"
            )

            cl = audit_checklist.build_audit_checklist(root, copy_review={})
            # Must pass strict audit checklist validation (no forbidden verdict/status keys)
            audit_checklist.validate_audit_checklist(cl)
            eq = cl["empirical_quality_checks"]
            self.assertEqual(eq["zh_no_data_advice_pages"], ["p02_advice_no_num"])
            self.assertEqual(eq["lightweight_source_garble_pages"], ["p03_garble"])
            self.assertIn("lightweight_source_garble_note", eq)
            self.assertIn("Coverage^-", eq["disconfirming_coverage_focus"])


if __name__ == "__main__":
    unittest.main()
