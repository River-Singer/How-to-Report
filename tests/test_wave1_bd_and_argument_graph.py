"""Wave 1 Tests: Inter-Slide Argument Graph, Unified BD Front-Door CLI & Storyline Bridge Integration."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
for p in (SHARED_SCRIPTS, HTR_SCRIPTS, EVAL_TOOLS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import argument_graph as ag  # noqa: E402
import bd_cli  # noqa: E402
import gcp_glm_eval_runner as gge  # noqa: E402
import presentation_storyline_bridge as psb  # noqa: E402
import prose_lint as pl  # noqa: E402


class ArgumentGraphTests(unittest.TestCase):
    def test_legacy_storyline_remains_backwards_compatible(self):
        legacy = psb.storyline_template("legacy-demo", "管理层")
        res = ag.validate_argument_graph(legacy)
        self.assertTrue(res["valid"])
        self.assertFalse(res["active"])
        self.assertEqual(res["errors"], [])

    def test_blocking_objection_and_inter_slide_continuity_enforced(self):
        broken = {
            "project_id": "broken-arg",
            "report_type": "explain",
            "audience_objections": [
                {"id": "Q1", "question": "1000点默认线是怎么算出来的？", "severity": "blocking"},
                {"id": "Q2", "question": "备查预算来自哪里？", "severity": "important", "answered_by_page_id": "p-missing"},
            ],
            "pages": [
                {"id": "p1", "role": "summary", "title": "基线", "claim": "人均仅 227 点", "answers_from_page_id": "p2"},
                {"id": "p2", "role": "argument", "title": "机制", "claim": "默认 1000 点覆盖 88.4%"},
            ],
        }
        res = ag.validate_argument_graph(broken)
        self.assertFalse(res["valid"])
        self.assertTrue(res["active"])
        codes = {e["code"] for e in res["errors"]}
        self.assertIn("unanswered_blocking_objection", codes)
        self.assertIn("objection_target_page_missing", codes)
        self.assertIn("backward_inter_slide_answer", codes)

    def test_non_decision_report_flags_forced_decision_page(self):
        sl = {
            "project_id": "explain-only",
            "report_type": "explain",
            "pages": [
                {"id": "p1", "role": "summary", "title": "基线", "claim": "合同覆盖 4,000 人"},
                {"id": "p2", "role": "decision", "title": "提请拍板", "claim": "提请现场批准 200 万预算"},
            ],
        }
        res = ag.validate_argument_graph(sl)
        self.assertTrue(res["valid"])
        warn_codes = {w["code"] for w in res["warnings"]}
        self.assertIn("forced_decision_in_non_decision_report", warn_codes)

    def test_render_report_plan_md_is_clean_written_argumentative_prose(self):
        brief = bd_cli.init_brief(mode="report", report_type="explain", topic="AI 办公额度动态管控", audience="研发副总裁")
        brief["known_facts"] = [
            {"id": "F1", "statement": "年度合同 1,200 万点、总费用 60 万元，覆盖 4,000 名工程师。", "source_id": "src-1", "trust_tier": "L1"},
        ]
        brief["proposed_pages"][0]["claim"] = "合同按人头均摊月均仅 250 点，放任消耗将提前耗尽额度"
        brief["proposed_pages"][1]["claim"] = "10 月启用 800 点默认动态档后月耗压降至 92–98 万点，89% 活跃用户无感"
        sl = bd_cli.brief_to_storyline(brief)
        md = ag.render_report_plan_md(sl)
        self.assertIn("# 《汇报方案》：AI 办公额度动态管控", md)
        self.assertIn("材料可信度台账", md)
        self.assertIn("听众预判追问与承接映射", md)
        self.assertIn("## 五、下一步安排与核验口径", md)
        lint_res = pl.lint_prose(md)
        self.assertEqual(lint_res["summary"]["blocker_count"], 0, lint_res["blockers"])


class UnifiedBdCliTests(unittest.TestCase):
    def test_enforces_four_iron_laws_and_pm_guardrails(self):
        bad_pm = bd_cli.init_brief(mode="pm", report_type="decision", topic="内部 AI 知识库平台")
        bad_pm["sources"] = [
            {"id": "src-rumor", "path": "asr.txt", "trust_tier": "L3", "verified_by_user": False},
        ]
        bad_pm["known_facts"] = [
            {"id": "F1", "statement": "隔壁事业部花了 200 万买搜索工具不好用。", "source_id": "src-rumor", "trust_tier": "L3"},
            {"id": "F2", "statement": "每人每天节省 20 分钟工时直接等价于净省现金 480 万元。", "source_id": "src-1", "trust_tier": "L2"},
        ]
        bad_pm["objective"] = "建设基于 MySQL 和 Kubernetes 的知识库并估算开发人天"
        bad_pm["questions_for_user"] = [
            {"question": "Q1", "decision_flip": "翻转方案"},
            {"question": "Q2", "decision_flip": ""},
            {"question": "Q3", "decision_flip": "翻转范围"},
            {"question": "Q4", "decision_flip": "超出上限"},
        ]
        res = bd_cli.check_brief(bad_pm)
        self.assertFalse(res["valid"])
        codes = {e["code"] for e in res["errors"]}
        self.assertIn("l3_unverified_fact_promoted", codes)
        self.assertIn("too_many_questions_per_round", codes)
        self.assertIn("question_missing_decision_flip", codes)
        self.assertIn("pm_engineering_scope_drift", codes)
        self.assertIn("track_a_hours_conflated_with_cash", codes)

    def test_end_to_end_cli_init_check_to_storyline_and_bridge_compile(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            brief_p = root / "bd-brief.json"
            sl_p = root / "storyline.json"
            plan_p = root / "汇报方案.md"

            self.assertEqual(bd_cli.main(["init", "--mode", "report", "--report-type", "explain", "--output", str(brief_p)]), 0)
            # Untouched init template must fail check (unfilled_template_placeholder)
            self.assertEqual(bd_cli.main(["check", "--input", str(brief_p)]), 1)

            brief = json.loads(brief_p.read_text(encoding="utf-8"))
            brief["objective"] = "说明云端 AI 办公额度动态分级管控的策略依据与 10-11 月实测成效"
            brief["sources"][0]["path"] = "inputs/contract_usage.csv"
            brief["core_contradiction"] = {
                "situation": "年度合同 1,200 万点覆盖 4,000 名工程师，月均仅 250 点/人。",
                "complication": "9 月放开试用月耗达 210 万点，按此趋势将提前耗尽合同。",
                "tension": "一刀切限 250 点会打断正常办公，不控则半年耗尽合同。",
            }
            brief["known_facts"][0]["statement"] = "年度合同 1,200 万点，覆盖 4,000 人。"
            brief["audience_objections"][0]["question"] = "默认 800 点额度是如何测算的？"
            brief["proposed_pages"][0]["claim"] = "全员按均摊仅 250 点/月，须分级动态管控"
            brief["proposed_pages"][1]["claim"] = "800 点默认档使月耗降至 95 万点，覆盖 89% 用户"
            brief_p.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")

            self.assertEqual(bd_cli.main(["check", "--input", str(brief_p)]), 0)
            self.assertEqual(bd_cli.main(["to-storyline", "--input", str(brief_p), "--output", str(sl_p), "--plan-md", str(plan_p)]), 0)
            self.assertTrue(sl_p.is_file())
            self.assertTrue(plan_p.is_file())

            storyline = json.loads(sl_p.read_text(encoding="utf-8"))
            audit = psb.audit_storyline(storyline)
            self.assertTrue(audit["valid"])
            self.assertTrue(audit["argument_graph"]["active"])
            self.assertTrue(audit["argument_graph"]["valid"])

            author, _report = psb.compile_storyline_to_author(storyline)
            self.assertEqual(author["brief"]["report_type"], "explain")
            self.assertTrue(len(author["sources"]) >= 1)
            p2 = next(p for p in author["pages"] if p["id"] == "p2-strategy")
            self.assertEqual(p2["metadata"]["argument_graph"]["answers_from_page_id"], "p1-baseline")

    def test_bd_cli_lens_returns_targeted_cards(self):
        res = bd_cli._run_lens_search("内部降本增效 释放工时 现金节省 财务口径", 8000)
        self.assertIn("loaded_ids", res)
        self.assertGreaterEqual(len(res["loaded_ids"]), 1)
        self.assertNotEqual(res["loaded_ids"], ["workflow"])

    def test_packaged_skills_include_wave1_scripts_and_clean_bd_entry(self):
        for rel in (
            "skills/how-to-report/scripts/argument_graph.py",
            "skills/how-to-report/scripts/bd_cli.py",
            "skills/report-audit/scripts/argument_graph.py",
            "business-discovery/scripts/argument_graph.py",
            "business-discovery/scripts/bd_cli.py",
        ):
            self.assertTrue((PROJECT_ROOT / rel).is_file(), f"missing packaged script: {rel}")
        bd_md = (PROJECT_ROOT / "business-discovery" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("bd_cli.py", bd_md)
        self.assertIn("decision_flip", bd_md)
        self.assertIn("How-to-Report", bd_md.split("---")[1])
        self.assertNotIn("Track A", bd_md.split("---")[1])


class QuotaGuardrailAndSuiteSanityTests(unittest.TestCase):
    def test_quota_detector_catches_429_and_zhipu_codes(self):
        self.assertTrue(gge._is_quota_error(429, "Too Many Requests"))
        self.assertTrue(gge._is_quota_error(400, '{"error":{"code":"1302","message":"并发限制"}}'))
        self.assertTrue(gge._is_quota_error(400, "套餐配额已用尽"))
        self.assertFalse(gge._is_quota_error(502, "Bad Gateway"))

    def test_sse_stream_reassembles_reasoning_and_chunked_tool_calls(self):
        chunks = [
            b'data: {"choices":[{"delta":{"reasoning_content":"Step 1: "}}]}\n',
            b'data: {"choices":[{"delta":{"reasoning_content":"check CSV."}}]}\n',
            b'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"ask_","arguments":"{\\"q"}}]}}]}\n',
            b'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"name":"user","arguments":"\\":1}"}}]},"finish_reason":"tool_calls"}],"usage":{"total_tokens":321}}\n',
            b"data: [DONE]\n",
        ]
        res = gge._parse_sse_stream(chunks)
        msg = res["choices"][0]["message"]
        self.assertEqual(msg["reasoning_content"], "Step 1: check CSV.")
        self.assertEqual(res["choices"][0]["finish_reason"], "tool_calls")
        self.assertEqual(res["usage"]["total_tokens"], 321)
        self.assertEqual(len(msg["tool_calls"]), 1)
        self.assertEqual(msg["tool_calls"][0]["function"]["name"], "ask_user")
        self.assertEqual(msg["tool_calls"][0]["function"]["arguments"], '{"q":1}')

    def test_bd_v1_benchmark_suite_manifest_and_files_exist(self):
        suite = PROJECT_ROOT / "evaluation" / "benchmarks" / "bd_v1_suite"
        manifest = json.loads((suite / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["cases"]), 3)
        for c in manifest["cases"]:
            cdir = suite / c["id"]
            self.assertTrue((cdir / "prompt.md").is_file(), c["id"])
            self.assertTrue((cdir / "persona.json").is_file(), c["id"])
            self.assertTrue((cdir / "inputs").is_dir(), c["id"])


if __name__ == "__main__":
    unittest.main()
