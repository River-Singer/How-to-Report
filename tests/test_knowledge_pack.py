"""Unit tests for deterministic Lightweight Knowledge Packer (`knowledge_pack.py`, AKR-05 v1)."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT / "skill-src" / "shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

import knowledge_pack as kp  # noqa: E402


class KnowledgePackTests(unittest.TestCase):
    def test_audit_bloat_on_real_skill_src_separates_tiers(self):
        idx = kp.KnowledgeIndex(scope="all")
        report = idx.audit_bloat()
        self.assertEqual(report["schema_version"], kp.SCHEMA_VERSION)
        self.assertGreater(report["total_files"], 100)
        self.assertGreater(report["by_tier"]["tier0_mandatory"]["files"], 0)
        self.assertGreater(report["by_tier"]["tier1_operational"]["files"], 50)
        self.assertGreater(report["by_tier"]["tier2_cold_theory"]["files"], 20)
        self.assertGreater(report["cold_theory_share_chars"], 0.10)

    def test_pack_compresses_context_and_keeps_tier2_cold_unless_expanded(self):
        idx = kp.KnowledgeIndex(scope="bd")
        res = idx.pack("预算超支 成本归因 博弈 决策分岔", budget_chars=18000, max_items=4, include_bodies=False)
        self.assertEqual(res["architecture_red_line"], "mandatory_tier0_and_user_facts_never_pruned")
        # Mandatory Tier-0 BD contracts are protected
        for mid in kp.TIER0_BD_IDS:
            if mid in idx.items:
                self.assertIn(mid, res["loaded_ids"])
        # Significant context compression over full 84-file BD corpus
        self.assertGreater(res["metrics"]["char_savings_ratio"], 0.70)
        self.assertGreater(res["metrics"]["excluded_cold_theory_count"], 20)
        # No Tier-2 cold theory leaked into default pack
        for doc in res["documents"]:
            self.assertNotEqual(doc["tier"], "tier2_cold_theory")

        # Escape hatch: explicit --expand pulls a specific Tier-2 philosophy card on demand
        expanded = idx.pack(
            "主要矛盾",
            budget_chars=24000,
            max_items=3,
            expand_ids=["principal-contradiction"],
            include_bodies=False,
        )
        self.assertIn("principal-contradiction", expanded["expanded_ids"])
        self.assertIn("principal-contradiction", expanded["loaded_ids"])

    def test_pack_closes_requires_dag_and_respects_budget_in_synthetic_fixture(self):
        with tempfile.TemporaryDirectory(prefix="kp-test-") as tmp:
            root = Path(tmp)
            bd = root / "knowledge" / "business-discovery"
            (bd / "philosophy").mkdir(parents=True)
            (root / "references").mkdir(parents=True)

            (root / "references" / "report-standard.md").write_text("# 汇报材料通用规范\n核心十条。\n", encoding="utf-8")
            (bd / "workflow.md").write_text("# BD工作过程\n核心流程。\n", encoding="utf-8")
            (bd / "base.md").write_text("# 基底前提\n前置定义。\n", encoding="utf-8")
            (bd / "budget.md").write_text("# 预算归因方法\n专门分析预算超支与价格数量拆解。\n", encoding="utf-8")
            (bd / "philosophy" / "deep.md").write_text("# 深度哲学\n预算超支的哲学本质讨论。\n", encoding="utf-8")

            catalog = {
                "version": "0.1",
                "entries": [
                    {"id": "workflow", "title": "BD工作过程", "summary": "主流程", "path": "workflow.md", "requires": [], "related": []},
                    {"id": "base-prereq", "title": "基底前提", "summary": "前置口径", "path": "base.md", "requires": [], "related": []},
                    {"id": "budget-method", "title": "预算归因方法", "summary": "预算超支与价量拆解", "path": "budget.md", "requires": ["base-prereq"], "related": []},
                    {"id": "deep-phil", "title": "深度哲学", "summary": "预算超支哲学讨论", "path": "philosophy/deep.md", "requires": [], "related": []},
                ],
            }
            (bd / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")

            idx = kp.KnowledgeIndex(root=root, scope="all")
            out = idx.pack("预算超支 价量拆解", budget_chars=4000, user_facts_chars=1500)
            self.assertEqual(out["user_facts_reserved_chars"], 1500)
            # Mandatory Tier-0 protected
            self.assertIn("workflow", out["mandatory_ids"])
            self.assertIn("ref-report-standard", out["mandatory_ids"])
            # Selected budget-method MUST drag in its required prerequisite base-prereq first
            self.assertIn("budget-method", out["loaded_ids"])
            self.assertIn("base-prereq", out["loaded_ids"])
            self.assertLess(out["loaded_ids"].index("base-prereq"), out["loaded_ids"].index("budget-method"))
            # Tier-2 deep-phil stays cold despite matching query keywords
            self.assertNotIn("deep-phil", out["loaded_ids"])
            self.assertEqual(out["metrics"]["excluded_cold_theory_count"], 1)
            self.assertTrue(any(h["id"] == "deep-phil" for h in out["escape_hatch"]["relevant_cold_theory_hints"]))

            # CLI smoke test
            proc = subprocess.run(
                [sys.executable, "-I", "-B", str(SHARED_SCRIPTS / "knowledge_pack.py"),
                 "--root", str(root), "pack", "--query", "预算超支", "--metadata-only"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            cli_data = json.loads(proc.stdout)
            self.assertIn("budget-method", cli_data["loaded_ids"])
            self.assertNotIn("text", cli_data["documents"][0])

    def test_stage4_micro_iteration_max4_visual_slot_and_recency_anchor(self):
        idx = kp.KnowledgeIndex(scope="all")
        # 1. Default max_items tightened from 6 -> 4 (conciseness tax fix) + reserved visual slot
        out_zh = idx.pack(
            "年度IT预算超支18%差异归因与追加320万元额度审批汇报",
            budget_chars=24000,
            include_bodies=False,
        )
        self.assertEqual(out_zh["max_items"], 4)
        self.assertLessEqual(len(out_zh["selected_optional"]), 4)
        self.assertTrue(out_zh["visual_slot_reserved"])
        self.assertIn(out_zh["visual_slot_id"], kp.VISUAL_CARD_IDS)
        self.assertIn(out_zh["visual_slot_id"], out_zh["loaded_ids"])
        # Tail recency anchor present as final top-level key for ZH voice/conciseness protection
        self.assertEqual(list(out_zh.keys())[-1], "recency_anchor")
        self.assertEqual(out_zh["recency_anchor"]["language"], "zh")
        self.assertIn("我/我们", out_zh["recency_anchor"]["rule_summary"])
        self.assertIn("请您/您看", out_zh["recency_anchor"]["rule_summary"])

        # 2. English query gets EN recency anchor AND retains visual slot without crowding out domain cards
        out_en = idx.pack(
            "Annual CAPEX budget overrun root cause diagnosis and supplemental funding approval for CFO",
            budget_chars=24000,
            include_bodies=False,
        )
        self.assertEqual(out_en["recency_anchor"]["language"], "en")
        self.assertIn(out_en["visual_slot_id"], kp.VISUAL_CARD_IDS)
        self.assertIn("open_fork", out_en["recency_anchor"]["rule_summary"])

        # 3. Explicit reserve_visual_slot=False & OOS & scope='bd' cleanly disable visual slot
        out_no_vis = idx.pack(
            "年度IT预算超支18%差异归因与追加320万元额度审批汇报",
            budget_chars=24000,
            include_bodies=False,
            reserve_visual_slot=False,
        )
        self.assertFalse(out_no_vis["visual_slot_reserved"])
        self.assertFalse(any(s.get("slot_role") == "visual_reserved" for s in out_no_vis["selected_optional"]))

        idx_bd = kp.KnowledgeIndex(scope="bd")
        out_bd = idx_bd.pack("年度IT预算超支审批", budget_chars=18000, include_bodies=False)
        self.assertFalse(out_bd["visual_slot_reserved"])
        self.assertIsNone(out_bd["visual_slot_id"])


if __name__ == "__main__":
    unittest.main()
