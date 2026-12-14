"""Unit and CLI regression tests for Step 1: capacity introspection, multi-error preflight, and caching."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED = ROOT / "skill-src" / "shared" / "scripts"
for _p in (str(SCRIPTS), str(SHARED)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from presentation_capacity import block_capacity, parse_split_ratios, plan_slide_capacity, slot_geometry
from presentation_preflight import preflight_document
from presentation_ui_blocks import UI_BLOCKS

ENGINE_CLI = SCRIPTS / "report_engine.py"


def _run_cli(*args):
    proc = subprocess.run(
        [sys.executable, "-B", str(ENGINE_CLI), *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc


def _sample_three_page_doc():
    return {
        "schema_version": "0.1",
        "project_id": "step1-multi-error",
        "revision": 1,
        "brief": {"audience": "决策班子", "purpose": "audience_report"},
        "sources": [{"id": "s1", "title": "内部台账"}],
        "facts": {"f_rate": {"value": "18%", "source_ref": "s1"}},
        "pages": [
            {
                "id": "p1",
                "kind": "layout",
                "intent": "summary",
                "blocks": [
                    {"id": "p1-hdr", "block": "slide_header", "title": "第一页汇总", "subtitle": "增长 {{fact:f_rate}}"},
                    {"id": "p1-kpi", "block": "kpi_strip", "items": [{"label": "达成率", "value": "{{fact:f_rate}}"}, {"label": "周期", "value": "4周"}]},
                    {"id": "p1-foot", "block": "source_footer", "text": "来源：内部台账"},
                ],
            },
            {
                "id": "p2",
                "kind": "layout",
                "intent": "analysis",
                "blocks": [
                    {"id": "p2-hdr", "block": "slide_header", "title": "第二页分栏"},
                    {
                        "id": "p2-split",
                        "block": "split",
                        "ratios": [3, 2],
                        "items": [
                            {"id": "p2-left", "block": "status_track", "items": [{"label": "方案", "status": "done", "note": "已通过"}, {"label": "试点", "status": "active", "note": "进行中"}, {"label": "验收", "status": "risk", "note": "待确认"}]},
                            {"id": "p2-right", "block": "callout_banner", "title": "关键结论", "text": "需加快数据接口核对。"},
                        ],
                    },
                    {"id": "p2-foot", "block": "source_footer", "text": "来源：内部台账"},
                ],
            },
            {
                "id": "p3",
                "kind": "layout",
                "intent": "decision",
                "blocks": [
                    {"id": "p3-hdr", "block": "slide_header", "title": "第三页结论"},
                    {"id": "p3-call", "block": "callout_banner", "title": "决议事项", "text": "确认试点范围并锁定复盘节点。"},
                    {"id": "p3-foot", "block": "source_footer", "text": "来源：内部台账"},
                ],
            },
        ],
    }


class CapacityIntrospectionTests(unittest.TestCase):
    def test_all_75_ui_blocks_return_valid_capacity_records(self):
        self.assertGreaterEqual(len(UI_BLOCKS), 75)
        for key in sorted(UI_BLOCKS):
            cap = block_capacity(key)
            self.assertEqual(cap["id"], f"ui.{key}")
            self.assertIn(cap["fit_verdict"], {"comfortable", "tight", "avoid"})
            self.assertGreater(cap["slot_width_px"], 0)
            self.assertGreater(cap["field_char_budgets"]["item_label_single_line"]["zh_chars"], 0)
            self.assertEqual(set(cap["split_suitability"]), {"full_1180", "wide_700", "half_576", "narrow_420"})

    def test_wide_schedule_vs_vertical_list_slot_suitability(self):
        gantt_narrow = block_capacity("ui.gantt_roadmap", slot_width=420, slot_height=496)
        self.assertEqual(gantt_narrow["fit_verdict"], "avoid")
        gantt_full = block_capacity("ui.gantt_roadmap", slot_width=1180, slot_height=496)
        self.assertEqual(gantt_full["fit_verdict"], "comfortable")

        callout_narrow = block_capacity("ui.callout_banner", slot_width=420, slot_height=496)
        self.assertEqual(callout_narrow["fit_verdict"], "comfortable")

        sankey_cap = block_capacity("ui.ft_chart", slot_width=440, chart_asset="chart.sankey")
        bar_cap = block_capacity("ui.ft_chart", slot_width=440, chart_asset="chart.bar")
        self.assertEqual(sankey_cap["fit_verdict"], "avoid")
        self.assertEqual(bar_cap["fit_verdict"], "tight")

    def test_plan_slide_capacity_detects_bad_split_assignment(self):
        good = plan_slide_capacity(["ui.gantt_roadmap", "ui.callout_banner"], mode="split", ratios=[2, 1])
        self.assertNotIn("ui.gantt_roadmap", good["avoid_blocks"])
        bad = plan_slide_capacity(["ui.gantt_roadmap", "ui.callout_banner"], mode="split", ratios=[1, 2])
        self.assertIn("ui.gantt_roadmap", bad["avoid_blocks"])
        self.assertEqual(bad["overall_fit"], "avoid")

    def test_cli_capacity_and_discover_slot_width(self):
        r1 = _run_cli("capacity", "ui.gantt_roadmap", "--split", "3:2")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        d1 = json.loads(r1.stdout)
        self.assertEqual(d1["id"], "ui.gantt_roadmap")
        self.assertAlmostEqual(d1["slot_width_px"], slot_geometry(split_ratios=parse_split_ratios("3:2"), slot_index=0)[0], places=1)

        r2 = _run_cli("capacity", "--blocks", "ui.gantt_roadmap,ui.callout_banner", "--split", "3:2")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        d2 = json.loads(r2.stdout)
        self.assertEqual(len(d2["slots"]), 2)

        r3 = _run_cli("discover", "ui.triage_flow", "--split", "3:2")
        self.assertEqual(r3.returncode, 0, r3.stderr)
        d3 = json.loads(r3.stdout)
        self.assertIn("capacity_at_slot", d3)
        self.assertEqual(d3["capacity_at_slot"]["id"], "ui.triage_flow")


class MultiErrorPreflightAndCacheTests(unittest.TestCase):
    def test_collect_all_errors_surfaces_multiple_blocks_and_pages_in_one_pass(self):
        doc = _sample_three_page_doc()
        # Break 2 blocks on p1 and 1 nested block inside p2's split; leave p3 valid.
        doc["pages"][0]["blocks"].append({"id": "bad_kpi", "block": "ui.kpi_strip"})
        doc["pages"][0]["blocks"].append({"id": "bad_tbl", "block": "ui.evidence_table"})
        doc["pages"][1]["blocks"][1]["items"][1] = {"id": "bad_nested", "block": "ui.status_track"}

        res = preflight_document(doc, collect_all_errors=True)
        self.assertFalse(res["valid"])
        summary = res["error_summary"]
        self.assertEqual(summary["failed_page_count"], 2)
        self.assertEqual(summary["total_error_count"], 3)
        self.assertEqual(len(summary["errors_by_page"]["p1"]), 2)
        self.assertEqual(len(summary["errors_by_page"]["p2"]), 1)
        self.assertNotIn("p3", summary["errors_by_page"])
        # Verify fix hints attached and p3 still passed!
        self.assertTrue(all("fix_hint" in e for e in summary["errors_by_page"]["p1"]))
        p3 = next(p for p in res["pages"] if p["page_id"] == "p3")
        self.assertTrue(p3["valid"])

        # Single-page measure on p3 must succeed without crashing on p1/p2!
        res_p3 = preflight_document(doc, page_ids=["p3"], collect_all_errors=True)
        self.assertTrue(res_p3["valid"])
        self.assertEqual(len(res_p3["pages"]), 1)

    def test_cli_measure_collects_errors_and_fail_fast_raises(self):
        doc = _sample_three_page_doc()
        doc["pages"][0]["blocks"].append({"id": "bad_kpi", "block": "ui.kpi_strip"})
        doc["pages"][1]["blocks"].append({"id": "bad_tbl", "block": "ui.evidence_table"})
        with tempfile.TemporaryDirectory() as td:
            author_path = Path(td) / "author.json"
            author_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

            r_collect = _run_cli("measure", "--input", author_path)
            self.assertEqual(r_collect.returncode, 1)
            payload = json.loads(r_collect.stdout)
            self.assertFalse(payload["valid"])
            self.assertEqual(payload["error_summary"]["failed_page_count"], 2)
            self.assertEqual(payload["error_summary"]["total_error_count"], 2)

            r_fast = _run_cli("measure", "--input", author_path, "--fail-fast")
            self.assertNotEqual(r_fast.returncode, 0)
            self.assertEqual(r_fast.stdout.strip(), "")
            self.assertIn("bad_kpi", r_fast.stderr)

    def test_incremental_cache_hits_unchanged_pages_and_invalidates_on_fact_or_page_change(self):
        doc = _sample_three_page_doc()
        with tempfile.TemporaryDirectory() as td:
            cache_dir = Path(td) / "htr-cache"
            r1 = preflight_document(doc, collect_all_errors=True, cache_dir=cache_dir)
            self.assertTrue(r1["valid"])
            self.assertEqual(r1["cache_stats"], {"enabled": True, "hits": 0, "misses": 3})

            # Edit only p2 -> p1 and p3 must hit cache!
            doc2 = copy.deepcopy(doc)
            doc2["pages"][1]["blocks"][0]["title"] = "第二页修改标题"
            r2 = preflight_document(doc2, collect_all_errors=True, cache_dir=cache_dir)
            self.assertTrue(r2["valid"])
            self.assertEqual(r2["cache_stats"], {"enabled": True, "hits": 2, "misses": 1})

            # Edit shared fact -> all pages invalidate!
            doc3 = copy.deepcopy(doc2)
            doc3["facts"]["f_rate"]["value"] = "24%"
            r3 = preflight_document(doc3, collect_all_errors=True, cache_dir=cache_dir)
            self.assertTrue(r3["valid"])
            self.assertEqual(r3["cache_stats"], {"enabled": True, "hits": 0, "misses": 3})

            # Security boundary: cache_dir inside Skill root must be rejected
            with self.assertRaises(ValueError):
                preflight_document(doc, collect_all_errors=True, cache_dir=SCRIPTS / "illegal-cache")


if __name__ == "__main__":
    unittest.main()
