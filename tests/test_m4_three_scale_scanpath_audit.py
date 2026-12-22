#!/usr/bin/env python3
"""M4 Regression Suite: Three-Scale Dialectical Audit, scanpath_deduction Gate, and Compact inspect-brief."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_checklist as ac  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
import ppt_runtime  # noqa: E402


class TestM4ThreeScaleScanpathAudit(unittest.TestCase):
    def _build_b1_broken_fixture(self, tmp_dir: Path) -> tuple[Path, Path, Path]:
        src_author = PROJECT / "evaluation" / "benchmarks" / "htr_v2_suite" / "B1-Broken" / "author.json"
        doc = json.loads(src_author.read_text(encoding="utf-8"))
        built = tmp_dir / "built"
        pptx = tmp_dir / "report.pptx"
        build_project(doc, built, geometry_policy="computed", for_audience=True)
        ppt_runtime.check_project(built)
        ppt_runtime.export_project(built, pptx, built / "tokens.json")
        cl = ac.build_audit_checklist(built, pptx_path=pptx)
        cl_path = built / "validation" / "audit-checklist.json"
        cl_path.parent.mkdir(parents=True, exist_ok=True)
        cl_path.write_text(json.dumps(cl, ensure_ascii=False, indent=2), encoding="utf-8")
        return built, pptx, cl_path

    def _fill_base_results(self, sc: dict, *, closure: str = "closed", gate: str = "pass", include_p1: bool = False) -> dict:
        res = copy.deepcopy(sc)
        res["auditor"]["method"] = "独立干净上下文三尺度盲读（inspect-brief 空间布局帧与逐页文本核查）"
        res["auditor"]["blind_first_read"] = True
        res["auditor"]["viewed_png_pages"] = list(res["pages_covered"])
        res["blind_first_read_reconstruction"] = {
            "without_proposal_doc": True,
            "reconstructed_storyline": "仅凭该备查页可见顶行三张单账号省钱指标卡与次行两张总费/单价图。",
            "inferred_report_goal": "前瞻预案备查：论证办公许可调整能否释放预算支持未来 AI 积分扩容。",
            "jargon_or_logic_friction": ["顶行单账号年省900元与次行两张图之间缺乏推导桥梁"] if closure == "broken" else [],
        }
        res["source_trust_checks"] = {
            "sources_graded": [
                {"source": "l1_office_license.csv", "tier": "L1", "note": "财务办公许可台账真源"}
            ],
            "l3_unverified_derivation_found": False,
        }
        for oid in ("A1_goal", "A2_audience", "A3_narrative_voice", "A4_argument_facts", "A5_visual_craft"):
            res["objectives"][oid]["status"] = "pass"
            res["objectives"][oid]["note"] = f"{oid} 独立核查完成。"
            res["objectives"][oid]["findings"] = []
        for hr in res["objectives"]["A3_narrative_voice"].get("headline_reviews") or []:
            hr["summarization_assessment"] = "主标题提炼了年净省 758 万元与单账号折算 1,562 点/月的核心判断。"
            hr["declarative_assessment"] = "采用自然完整书面陈述句，无看板标签腔与电报残句。"
            hr["verdict"] = "pass"
            hr["suggested_rewrite"] = None
        for cc in res["objectives"]["A5_visual_craft"].get("carrier_challenges") or []:
            cc["cognitive_role"] = "量化对比与结构拆解（chart）"
            cc["competing_alternatives"] = [
                {
                    "modality": "chart",
                    "candidate": "ui.budget_bridge + chart.sankey",
                    "comparison": "瀑布桥图可直接拆解 1260.8 万如何扣减至 502.8 万，比堆叠柱+双涨价折线更直观。",
                }
            ]
            cc["enrichment_check"] = "缺少从 Pro 1,680 切换至 Lite 780 的跨档差价与 0.048 元/点换算锚点。"
            cc["verdict"] = "keep"
            cc["recommended_carrier"] = None
            cc["rationale"] = "先记录载体评估用于独立测试 scanpath_deduction 门禁。"
        if "A8_cognitive_translation" in res["objectives"]:
            res["objectives"]["A8_cognitive_translation"]["status"] = "pass"
            res["objectives"]["A8_cognitive_translation"]["note"] = "A8 逐页核查完成。"
            for pc in res["objectives"]["A8_cognitive_translation"]["page_checks"]:
                pc["preserved"] = ["FY26 总年费 1,260.8 万与 FY27 502.8 万"]
                pc["simplified"] = ["未直接展示席位降级人数 5,000 席与冗余裁剪 1,980 席"]
                pc["omitted"] = ["Pro 1,680 降为 Lite 780 的跨档价差推导"]
                pc["critical_distortion"] = False
        for sp in res.get("scanpath_deduction") or []:
            sp["entry_element"] = "顶行 KPI 条（单账号年省 900 元 / 月省 75 元 / 折合 1,562 点）"
            sp["hops_observed"] = [
                "Hop 1 顶行抛出三个单账号省钱结论（900 元/年、75 元/月、1,562 点/月）",
                "Hop 2 次行左图仅画总年费堆叠柱、右图仅画 Pro/Lite 各自涨价折线，均无法推出 900 元或 1,562 点",
            ]
            sp["deductive_closure"] = closure
            sp["broken_link_diagnosis"] = (
                "Hop 1 结论无法从 Hop 2 画面推导：右图两条单价线同时上扬，未呈现 Pro(1680)→Lite(780) 的跨档差额 900 元及 0.048 元/点折算关系。"
                if closure == "broken"
                else ""
            )
        if include_p1:
            pid = res["scanpath_deduction"][0]["page_id"]
            res["objectives"]["A4_argument_facts"]["status"] = "fail"
            res["objectives"]["A4_argument_facts"]["findings"].append({
                "severity": "P0",
                "page_id": pid,
                "summary": "页内阅读路径推导断裂：顶行单账号省钱 KPI 无法由次行总费堆叠图与涨价折线推导得出。",
                "resolved": False,
            })
        res["gate_status"] = gate
        res["notes"] = "三尺度独立审计完成。"
        return res

    def test_01_inspect_brief_and_compact_scaffold_on_b1_broken(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            built, pptx, cl_path = self._build_b1_broken_fixture(Path(tmp))
            cl = json.loads(cl_path.read_text(encoding="utf-8"))
            self.assertEqual(cl["scanpath_deduction_pages"], ["b1-broken-backup"])

            brief = ac.build_auditor_inspect_brief(built, checklist_source=cl_path)
            self.assertEqual(brief["schema"], "how-to-report.auditor-inspect-brief.v1")
            self.assertEqual(brief["page_count"], 1)
            pg = brief["pages"][0]
            self.assertEqual(pg["page_id"], "b1-broken-backup")
            self.assertGreaterEqual(len(pg["spatial_reading_order"]), 3)
            self.assertTrue(any("900" in ln for ln in pg["rendered_lines"]))

            sc = ac.build_audit_scaffold(
                cl_path, build_dir=built, pptx_path=pptx,
                include_blind_storyline=True, include_scanpath_deduction=True,
            )
            self.assertIn("scanpath_deduction", sc)
            self.assertEqual(len(sc["scanpath_deduction"]), 1)
            self.assertEqual(sc["scanpath_deduction"][0]["page_id"], "b1-broken-backup")
            # Compactness check: single-slide scaffold must stay compact (< 4.5 KB)
            self.assertLess(len(json.dumps(sc, ensure_ascii=False, indent=2)), 4500)

    def test_02_verify_hard_blocks_broken_scanpath_and_accepts_closed_scanpath(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            built, pptx, cl_path = self._build_b1_broken_fixture(Path(tmp))
            sc = ac.build_audit_scaffold(
                cl_path, build_dir=built, pptx_path=pptx,
                include_blind_storyline=True, include_scanpath_deduction=True,
            )

            # 1. Broken scanpath without matching P0/P1 finding -> rejected
            bad_no_finding = self._fill_base_results(sc, closure="broken", gate="blocked", include_p1=False)
            with self.assertRaisesRegex(ac.AuditValidationError, "P0/P1 finding"):
                ac.verify_audit_results(cl_path, bad_no_finding, build_dir=built, pptx_path=pptx)

            # 2. Broken scanpath attempting to claim gate_status='pass' -> rejected!
            bad_overclaim = self._fill_base_results(sc, closure="broken", gate="pass", include_p1=True)
            with self.assertRaisesRegex(ac.AuditValidationError, "overclaims gate_status"):
                ac.verify_audit_results(cl_path, bad_overclaim, build_dir=built, pptx_path=pptx)

            # 3. Broken scanpath properly blocked with P0 finding -> valid=True, gate='blocked', delivery_approved=False!
            good_blocked = self._fill_base_results(sc, closure="broken", gate="blocked", include_p1=True)
            out_blk = ac.verify_audit_results(cl_path, good_blocked, build_dir=built, pptx_path=pptx)
            self.assertTrue(out_blk["valid"])
            self.assertEqual(out_blk["gate_status"], "blocked")
            self.assertFalse(out_blk["status_stages"]["delivery_approved"])
            self.assertTrue(out_blk["scanpath_deduction_verified"])
            self.assertEqual(len(out_blk["scanpath_breaks"]), 1)
            self.assertEqual(out_blk["scanpath_breaks"][0]["page_id"], "b1-broken-backup")

            # 4. Closed scanpath on clean slide -> valid=True, gate='pass', delivery_approved=True!
            good_closed = self._fill_base_results(sc, closure="closed", gate="pass", include_p1=False)
            out_pass = ac.verify_audit_results(cl_path, good_closed, build_dir=built, pptx_path=pptx)
            self.assertTrue(out_pass["valid"])
            self.assertEqual(out_pass["gate_status"], "pass")
            self.assertTrue(out_pass["status_stages"]["delivery_approved"])
            self.assertTrue(out_pass["scanpath_deduction_verified"])
            self.assertEqual(out_pass["scanpath_breaks"], [])

    def test_03_report_audit_skill_md_encodes_three_scale_audit_and_stays_concise(self) -> None:
        ra_md = (PROJECT / "skill-src" / "report-audit" / "SKILL.md").read_text(encoding="utf-8")
        for tok in (
            "三尺度辩证审计", "宏观尺度", "中观尺度", "微观尺度",
            "scanpath_deduction", "deductive_closure", "inspect-brief",
            "blind_first_read_reconstruction", "headline_reviews", "L1 > L2 > L3 > L4",
        ):
            self.assertIn(tok, ra_md)
        self.assertLess(len(ra_md), 5500)


if __name__ == "__main__":
    unittest.main()
