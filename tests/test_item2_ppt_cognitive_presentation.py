"""Unit & packaged-CLI tests for Item 2: PPT Engine Cognitive Presentation Pack.

Verifies:
1. Signed `item2_visual_calibration_priors.v1.json` (SlideAudit 2,400 slides + Slides-Align 1,326 evals)
   with 0% deck/topic overlap and Level-1 hard fallback when missing or tampered.
2. `presentation_vrc.py`: 12-class Visual Task Ontology separating VT08_FLOW / VT09_PROCESS / VT11_DEPENDENCY,
   Cleveland-McGill channel ranking, Draco hard/soft constraints, and cross-modal text-visual fidelity auditor.
3. `presentation_modality.py`: 4-channel Modality Allocation (`live_oral | async_read | hybrid`) preserving
   the locked 200 CJK hard cap and first-class `speaker_notes`.
4. `presentation_segmentation.py`: anti-split-attention binding groups + Progressive Disclosure multi-step split.
5. `attention_contract` emission during normal `analyze_page` / packaged `report_engine.py route` (`python -I`).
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
if str(HTR_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(HTR_SCRIPTS))


class TestItem2PPTCognitivePresentation(unittest.TestCase):
    def test_01_signed_item2_priors_zero_overlap_and_tamper_fallback(self) -> None:
        import presentation_content_diagnostics as pcd

        # Default runtime mode is pure deterministic (offline SlideAudit ML priors archived)
        default_payload, default_status = pcd.load_verified_item2_priors()
        self.assertIsNone(default_payload)
        self.assertEqual(default_status["mode"], "level1_deterministic")

        src = PROJECT_ROOT / "archive" / "ml-experiments" / "priors" / "item2_visual_calibration_priors.v1.json"
        payload, status = pcd.load_verified_item2_priors(priors_path=src)
        self.assertTrue(status["priors_loaded"], status)
        self.assertEqual(status["mode"], "verified_signed_priors")
        assert payload is not None
        self.assertTrue(payload["source_provenance"]["public_open_license_only"])
        self.assertFalse(payload["source_provenance"]["corporate_data_included"])
        self.assertEqual(payload["slideaudit_visual_calibration"]["deck_group_overlap_train_test"], 0)
        self.assertEqual(payload["slides_align_scenario_calibration"]["topic_group_overlap_train_test"], 0)
        self.assertGreater(payload["slideaudit_visual_calibration"]["defect_models"]["excessive_text"]["heldout_eval"]["roc_auc"], 0.75)
        self.assertGreater(payload["slides_align_scenario_calibration"]["heldout_pairwise_eval"]["roc_auc"], 0.80)

        with tempfile.TemporaryDirectory() as td:
            tampered = Path(td) / "tampered.json"
            doc = json.loads(src.read_text(encoding="utf-8"))
            doc["payload"]["attention_contract_thresholds"]["clutter_index_high_advisory"] = 0.99
            tampered.write_text(json.dumps(doc), encoding="utf-8")
            p2, s2 = pcd.load_verified_item2_priors(priors_path=tampered)
            self.assertIsNone(p2)
            self.assertEqual(s2["mode"], "level1_hard_fallback")
            self.assertIn("tampered", s2["reason"])

            p3, s3 = pcd.load_verified_item2_priors(priors_path=Path(td) / "missing.json")
            self.assertIsNone(p3)
            self.assertEqual(s3["mode"], "level1_hard_fallback")

    def test_02_vrc_12_class_ontology_cleveland_mcgill_draco_and_cross_modal(self) -> None:
        import presentation_vrc as vrc

        self.assertEqual(len(vrc.VISUAL_TASK_ONTOLOGY), 12)
        t_flow = vrc.classify_visual_task("展示年度预算分配与转化漏斗流失比例")
        t_proc = vrc.classify_visual_task("跨部门六步审批泳道流转与角色交接")
        t_dep = vrc.classify_visual_task("关键路径前置依赖阻塞与根因触发条件")
        t_verb = vrc.classify_visual_task("第三部分飞书审批申请表单模板原样照搬")
        self.assertEqual(t_flow["primary_task"], "VT08_FLOW")
        self.assertEqual(t_proc["primary_task"], "VT09_PROCESS")
        self.assertEqual(t_dep["primary_task"], "VT11_DEPENDENCY")
        self.assertEqual(t_verb["primary_task"], "VT12_VERBATIM_CARRIER")

        # Cleveland-McGill ordering
        p_pos = vrc.score_visual_encoding_channel("position_common_scale")["precision_score"]
        p_len = vrc.score_visual_encoding_channel("length")["precision_score"]
        p_area = vrc.score_visual_encoding_channel("area")["precision_score"]
        p_col = vrc.score_visual_encoding_channel("color_saturation_hue")["precision_score"]
        self.assertGreater(p_pos, p_len)
        self.assertGreater(p_len, p_area)
        self.assertGreater(p_area, p_col)

        # Draco hard violations
        d1 = vrc.evaluate_draco_constraints(
            visual_task="VT01_COMPARISON",
            block_id="ui.bar_chart",
            encoding_spec={"mark": "bar", "zero_baseline": False},
        )
        self.assertFalse(d1["valid"])
        self.assertEqual(d1["hard_violations"][0]["rule"], "H1_NON_ZERO_BAR_BASELINE")

        d4 = vrc.evaluate_draco_constraints(
            visual_task="VT11_DEPENDENCY",
            block_id="ui.quadrant_matrix",
        )
        self.assertFalse(d4["valid"])
        self.assertEqual(d4["hard_violations"][0]["rule"], "H4_TASK_RELATION_CONFUSION")

        # Cross-modal causal overclaim & numeric direction mismatch
        bad_page = {
            "id": "p-cross-modal-bad",
            "title": "培训投入直接导致缺陷率大幅增长",
            "blocks": [
                {"id": "b1", "block": "ui.quadrant_matrix", "values": [120, 95, 70]},
            ],
        }
        cm = vrc.audit_cross_modal_fidelity(bad_page)
        codes = {f["code"] for f in cm["findings"]}
        self.assertIn("causal_overclaim_on_non_causal_visual", codes)
        self.assertIn("numeric_direction_mismatch", codes)

    def test_03_modality_allocation_and_cognitive_segmentation(self) -> None:
        import presentation_modality as pm
        import presentation_segmentation as ps

        dense_slide = {
            "id": "p-dense",
            "intent": "architecture",
            "title": "全域微服务治理与跨区调度架构总览",
            "blocks": [
                {
                    "id": "topo-1",
                    "block": "ui.process_flow",
                    "nodes": [{"id": f"n{i}", "label": f"核心业务处理节点模块名称{i}"} for i in range(10)],
                    "edges": [{"from": f"n{i}", "to": f"n{i+1}"} for i in range(10)],
                },
                {
                    "id": "note-box",
                    "block": "ui.callout_banner",
                    "text": "如图左上方模块所示，需要结合图例说明逐条查看各节点在异常回滚与跨机房容灾切换时的前置约束条件与阈值配置，此处补充大量说明性文字使其超过两百字阈值以验证通道分流策略与渐进式拆分建议能够准确触发并返回可执行步骤，同时确认不会放宽主规范的两百字硬红线。",
                },
            ],
        }
        alloc_live = pm.allocate_modality(dense_slide, delivery_mode="live_oral")
        alloc_async = pm.allocate_modality(dense_slide, delivery_mode="async_read")
        self.assertLess(
            alloc_live["channels"]["on_slide_text_anchor"]["cjk_target"],
            alloc_async["channels"]["on_slide_text_anchor"]["cjk_target"],
        )
        self.assertEqual(alloc_async["channels"]["on_slide_text_anchor"]["cjk_hard_max"], 200)
        self.assertTrue(alloc_live["channels"]["speaker_notes"]["first_class"])
        self.assertTrue(alloc_live["channels"]["speaker_notes"]["required"])
        self.assertFalse(alloc_live["channels"]["speaker_notes"]["populated"])
        self.assertTrue(alloc_live["rebalance_flags"]["shift_to_speaker_notes"])

        seg = ps.plan_cognitive_segmentation(dense_slide)
        self.assertEqual(seg["split_attention_risk"], "high")
        self.assertTrue(seg["progressive_disclosure"]["recommended"])
        self.assertGreaterEqual(seg["progressive_disclosure"]["step_count"], 2)

    def test_04_packaged_route_and_attention_contract_isolated_python(self) -> None:
        pkg_engine = PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "report_engine.py"
        cp = subprocess.run(
            [
                sys.executable, "-I", str(pkg_engine), "route", "--full",
                "--intent", "展示关键路径前置依赖阻塞与风险触发分岔",
                "--delivery-mode", "live_oral",
            ],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        out = json.loads(cp.stdout)
        self.assertEqual(out["vrc_plan"]["primary_task"], "VT11_DEPENDENCY")
        self.assertEqual(out["modality_profile"]["delivery_mode"], "live_oral")
        self.assertTrue(out["modality_profile"]["channels"]["speaker_notes"]["first_class"])

        # Verify archived ML prior is NOT shipped in skills/how-to-report/, while deterministic scripts ARE
        self.assertFalse((PROJECT_ROOT / "skills" / "how-to-report" / "assets" / "design-system" / "item2_visual_calibration_priors.v1.json").exists())
        for mod in ("presentation_vrc.py", "presentation_modality.py", "presentation_segmentation.py", "presentation_doctor.py"):
            self.assertTrue((PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / mod).is_file())

        # Verify packaged SKILL.md is cleanly structured (no artificial 6 KB compression cap per 2026-12-22 directive)
        htr_pkg_txt = (PROJECT_ROOT / "skills" / "how-to-report" / "SKILL.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(len([ln for ln in htr_pkg_txt.splitlines() if ln.startswith("## ")]), 5)


if __name__ == "__main__":
    unittest.main()
