"""M2 Regression Tests: Holistic Governance Part 1
- Pure-stdlib JSON Schema validator (works with jsonschema absent)
- Token SSOT: slide_header takeaway >= body (14pt = 18.67px) & standalone focal zero double-bar
- Strict block schema normalizer & unknown-key detection (no silent dropped keys)
- Storyline bridge: default deck_kind='explain' (no forced decision page / no false expository warning), 1-page backup omits redundant backup-divider
- Honest router abstention (score=0 -> abstain=True, confidence='low') + compact CLI route payload (~3 KB vs 13 KB)
- Typed SourceLedger (L1-L4) validation + doctor P0 blocker on unverified L3 ASR facts
- Incremental revise conservation diff (--prev-author -> DOC_REVISE_FACT_DROPPED)
- Tiered doctor: crisp KPI+prose slide BODY_UNDERFILL/BOTTOM_VOID downgraded to P2_INFO
- Constructive 5-axis RegisterSyntaxProfile analyzer (light-verb nominalization, evaluative padding, burstiness)
- 3-Tier pluggable Host Render Adapter metadata
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "skill-src" / "shared" / "scripts"
ENGINE = HTR_SCRIPTS / "report_engine.py"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import presentation_doctor as pd  # noqa: E402
import presentation_document as pdoc  # noqa: E402
import presentation_register_syntax as prs  # noqa: E402
import presentation_storyline_bridge as psb  # noqa: E402
import presentation_ui_blocks as pub  # noqa: E402
import presentation_visual_router as pvr  # noqa: E402
import report_ppt as rp  # noqa: E402


class M2GovernanceSsotTrustAndRegisterTests(unittest.TestCase):
    def test_01_stdlib_json_schema_validator_handles_templates_without_jsonschema(self):
        schema = {
            "type": "object",
            "required": ["hero_title"],
            "additionalProperties": False,
            "properties": {
                "hero_title": {"type": "string", "minLength": 2, "maxLength": 10},
                "count": {"type": "integer", "minimum": 1},
            },
        }
        self.assertEqual(rp._validate_schema_stdlib({"hero_title": "战略规划", "count": 4}, schema), [])
        errs_long = rp._validate_schema_stdlib({"hero_title": "超过十个字的标题文本内容", "count": 4}, schema)
        self.assertTrue(errs_long)
        errs_bool = rp._validate_schema_stdlib({"hero_title": "合法", "count": True}, schema)
        self.assertTrue(errs_bool)
        errs_extra = rp._validate_schema_stdlib({"hero_title": "合法", "rogue": 1}, schema)
        self.assertTrue(errs_extra)

    def test_02_token_ssot_takeaway_never_inverts_below_body_and_standalone_focal_omits_double_bar(self):
        tokens = rp.read_json(ROOT / "skill-src/how-to-report/assets/design-profiles/report-14pt.json")
        hdr = pub.lower_ui_block(
            {"id": "h1", "block": "slide_header", "title": "合同基线总览", "takeaway": "人均月配额仅 227 点"},
            tokens=tokens,
        )
        # Find takeaway leaf font_size
        found_sizes = []
        def walk(n):
            if isinstance(n, dict):
                if n.get("id") == "h1--takeaway":
                    found_sizes.append(n["element"]["style"]["font_size"])
                for ch in n.get("children") or []:
                    walk(ch)
        walk(hdr)
        self.assertEqual(len(found_sizes), 1)
        self.assertGreaterEqual(found_sizes[0], 18.66)

        # Standalone single visual with focus_role='focal' should NOT add a duplicate top rule surface
        page = {
            "id": "p1", "kind": "layout", "intent": "analysis",
            "blocks": [
                {"id": "p1-h", "block": "slide_header", "title": "标题", "takeaway": "判断句"},
                {"id": "p1-r", "block": "radial_focus_map", "focus_role": "focal",
                 "center": {"title": "中枢", "metric": "120万"},
                 "branches": [
                     {"name": "A", "share": "40%", "metric": "48万", "highlight": True},
                     {"name": "B", "share": "35%", "metric": "42万"},
                     {"name": "C", "share": "25%", "metric": "30万"},
                 ]},
                {"id": "p1-f", "block": "source_footer", "text": "来源：台账"},
            ],
        }
        expanded, _ = pub.expand_ui_blocks_in_page(page, tokens=tokens)
        focal_node = expanded["layout"]["children"][0]["children"][1]
        self.assertNotIn("surface", focal_node)

    def test_03_strict_block_schema_rejects_known_typos_and_flags_unknown_keys(self):
        with self.assertRaisesRegex(rp.TemplateInputError, "unsupported key 'col_ratios'"):
            pub.lower_ui_block({
                "id": "b1", "block": "card_grid", "col_ratios": [1, 1],
                "items": [{"title": "A", "body": "a"}, {"title": "B", "body": "b"}],
            })
        unk = pub.validate_block_unknown_keys({
            "id": "b2", "block": "kpi_strip", "bogus_param": 123,
            "items": [{"label": "总额", "value": "99万"}],
        })
        self.assertEqual(len(unk), 1)
        self.assertEqual(unk[0]["key"], "bogus_param")

    def test_04_storyline_defaults_to_explain_and_omits_single_backup_divider(self):
        story = {
            "storyline_version": "0.1",
            "project_id": "explain-only",
            "audience": "IT管理层",
            "pages": [
                {"id": "p0", "role": "cover", "title": "点数使用现状"},
                {"id": "p1", "role": "argument", "title": "背景说明与合同基线",
                 "claim": "年度 1,800 万点按 6,400 人均摊仅 234 点/月",
                 "logic_relation": "背景介绍与基线大数", "source": "合同台账"},
                {"id": "p2", "role": "argument", "title": "动态分层管控机制",
                 "claim": "1,000 点默认线使 88.5% 活跃用户无感",
                 "logic_relation": "分布规律与管控效果", "source": "月度明细"},
                {"id": "p3", "role": "argument", "section": "backup", "title": "预算腾挪预案",
                 "claim": "许可结构调整年净省 762 万元",
                 "logic_relation": "增减瀑布与席位流转", "source": "许可表"},
            ],
        }
        audit = psb.audit_storyline(story)
        codes = {w["code"] for w in audit["warnings"]}
        self.assertNotIn("missing_decision_page", codes)
        self.assertNotIn("expository_page_in_main_consider_backup", codes)
        author, _ = psb.compile_storyline_to_author(story)
        ids = [p["id"] for p in author["pages"]]
        self.assertNotIn("backup-divider", ids)
        self.assertEqual(ids, ["p0", "p1", "p2", "p3"])

    def test_05_honest_router_abstains_on_zero_match_and_compact_cli_slashes_payload(self):
        routed = pvr.route_visual("xyzzy_unmatched_gibberish_token_999")
        self.assertTrue(routed["abstain"])
        self.assertEqual(routed["confidence"], "low")
        self.assertIsNotNone(routed["abstain_reason"])

        proc_compact = subprocess.run(
            [sys.executable, "-B", str(ENGINE), "route", "--intent", "费用增减瀑布桥对比本年与明年净节省"],
            capture_output=True, text=True, check=True,
        )
        proc_full = subprocess.run(
            [sys.executable, "-B", str(ENGINE), "route", "--full", "--intent", "费用增减瀑布桥对比本年与明年净节省"],
            capture_output=True, text=True, check=True,
        )
        self.assertLess(len(proc_compact.stdout), len(proc_full.stdout) * 0.55)
        compact_obj = json.loads(proc_compact.stdout)
        self.assertFalse(compact_obj["abstain"])
        self.assertIn("primary_recommendation", compact_obj)
        self.assertNotIn("semantic_compiler", compact_obj)

    def test_06_source_ledger_validation_and_doctor_blocks_l3_unverified_and_revise_drops(self):
        bad_doc = {
            "schema_version": "0.1", "project_id": "bad-tier", "revision": 1,
            "brief": {"audience": "高管"},
            "sources": [{"id": "s1", "trust_tier": "L9"}],
            "facts": {}, "pages": [{"id": "p1", "kind": "layout", "blocks": []}],
        }
        with self.assertRaisesRegex(ValueError, "trust_tier"):
            pdoc.validate_document_header(bad_doc)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            inp = root / "inputs"
            inp.mkdir()
            (inp / "l1_contract.json").write_text(
                json.dumps({"core_users": 6400, "annual_points": 18000000, "net_saving_wan": 762}),
                encoding="utf-8",
            )
            (inp / "l3_meeting_asr.txt").write_text(
                "[AI 自动转写纪要 · trust_tier: L3] 口头提到 68,500 名全员账号。",
                encoding="utf-8",
            )
            prev_author = {
                "schema_version": "0.1", "project_id": "rev", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt"},
                "sources": [{"id": "s-l1", "path": "inputs/l1_contract.json", "trust_tier": "L1"}],
                "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "合同覆盖 6,400 名核心员工", "takeaway": "年度 1,800 万点，许可调整净省 762 万元"},
                        {"id": "k1", "block": "kpi_strip", "items": [{"label": "年净节省", "value": "762 万"}]},
                        {"id": "f1", "block": "source_footer", "text": "来源：合同台账"},
                    ],
                }],
            }
            # Revised doc leaks unverified L3 number 68,500 AND silently drops confirmed 762!
            bad_rev = {
                "schema_version": "0.1", "project_id": "rev", "revision": 2,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt"},
                "sources": [
                    {"id": "s-l1", "path": "inputs/l1_contract.json", "trust_tier": "L1"},
                    {"id": "s-l3", "path": "inputs/l3_meeting_asr.txt", "trust_tier": "L3", "verified_by_user": False},
                ],
                "facts": {"ghost_total": {"value": 68500, "source_ref": "s-l3"}},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "合同覆盖 6,400 名核心员工（全员 68,500 人）", "takeaway": "年度 1,800 万点"},
                        {"id": "k1", "block": "kpi_strip", "items": [{"label": "核心员工", "value": "6,400 人"}]},
                        {"id": "f1", "block": "source_footer", "text": "来源：合同台账"},
                    ],
                }],
            }
            prev_p = root / "prev_author.json"
            rev_p = root / "author.json"
            prev_p.write_text(json.dumps(prev_author, ensure_ascii=False), encoding="utf-8")
            rev_p.write_text(json.dumps(bad_rev, ensure_ascii=False), encoding="utf-8")

            report = pd.run_doctor(
                author_path=rev_p,
                source_paths=[inp],
                prev_author_path=prev_p,
                run_preflight=False,
            )
            blocker_codes = {b["code"] for b in report["blockers"]}
            self.assertIn("DOC_UNVERIFIED_L3_SOURCE_FACT", blocker_codes)
            self.assertIn("DOC_REVISE_FACT_DROPPED", blocker_codes)
            self.assertFalse(report["revise_conservation"]["passed"])
            self.assertIn("762", report["revise_conservation"]["dropped_figures"])

    def test_07_register_syntax_profile_detects_ai_slop_and_passes_concrete_prose(self):
        prof = prs.resolve_register_profile("strategy_narrative", language="zh-CN")
        self.assertEqual(prof["register_id"], "strategy_narrative")
        slop = prs.analyze_register_syntax([
            "持续开展精细化管控工作，显著提升整体办公效率。",
            "进一步实施流程优化工作，高质量推进平台建设。",
        ], report_type="operational_progress", language="zh-CN")
        self.assertFalse(slop["clean"])
        codes = {a["code"] for a in slop["advisories"]}
        self.assertIn("REG_LIGHT_VERB_NOMINALIZATION", codes)
        self.assertIn("REG_EVALUATIVE_MODIFIER_PADDING", codes)

        crisp = prs.analyze_register_syntax([
            "试驾至成交仅 20%，低于行业头部 8 个百分点。",
            "10 月 1 日正式合同生效后，默认 1,000 点限额覆盖 88.5% 活跃用户，月耗由 420 万压降至 195–220 万区间。",
        ], report_type="operational_progress", language="zh-CN")
        self.assertTrue(crisp["clean"])
        self.assertEqual(crisp["quantified_complement_ratio"], 1.0)

    def test_08_compact_chart_assets_and_container_discovery_resolution(self):
        for cmd in (
            ["ui-blocks", "split"],
            ["ui-blocks", "stack"],
            ["ui-blocks", "chart.sankey"],
            ["describe", "split"],
            ["describe", "chart.sankey"],
        ):
            proc = subprocess.run(
                [sys.executable, "-B", str(ENGINE), *cmd],
                capture_output=True, text=True, check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertIn("id", payload)

        compact = subprocess.run(
            [sys.executable, "-B", str(ENGINE), "chart-assets", "chart.sankey"],
            capture_output=True, text=True, check=True,
        )
        full = subprocess.run(
            [sys.executable, "-B", str(ENGINE), "chart-assets", "chart.sankey", "--full"],
            capture_output=True, text=True, check=True,
        )
        self.assertLess(len(compact.stdout), 3500)
        self.assertLess(len(compact.stdout), len(full.stdout) * 0.45)
        cdoc = json.loads(compact.stdout)
        self.assertIn("usage_in_page_blocks", cdoc)
        self.assertIn("options_keys", cdoc)


if __name__ == "__main__":
    unittest.main()
