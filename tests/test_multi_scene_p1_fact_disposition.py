"""Stage P1 Regression & Contract Tests: `fact_disposition` Ledger & Disclosure / Co-Visible Hard Gates.

Verifies:
1. Clean `scene_brief` + `fact_registry` + `fact_disposition` builds cleanly, passes
   `validate_audit_checklist()` with ZERO `FORBIDDEN_CHECKLIST_KEYS`, and passes `verify_audit_results()`.
2. Unauthorized disclosure leakage is deterministically caught & blocks `verify_audit_results()` (exit 2)
   across ALL 4 surfaces: main slides, backup slides, speaker `notes`, embedded chart/table data,
   plus disposition-ledger mislabeling.
3. Same-page `requires_co_visible` qualifier lock blocks when qualifier `F2` is omitted, hidden only in
   speaker `notes`, or pushed to a separate `backup` page — and passes when visibly co-located on the
   same page as `F1`.
4. Silent omission from `fact_disposition`, empty `reason`, or main/backup section mismatch is caught
   and blocks cleanly.
5. `presentation_storyline_bridge` passes through `fact_registry` & `fact_disposition`, and packaged
   copies in `skills/how-to-report`, `skills/report-audit`, and `business-discovery` run cleanly under
   isolated `python -I`.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_checklist as ac  # noqa: E402
import fact_disposition as fd  # noqa: E402
import presentation_compiler as pcomp  # noqa: E402
import presentation_storyline_bridge as bridge  # noqa: E402


def _pilot_fact_registry() -> list[dict]:
    return [
        {
            "id": "F1",
            "text": "三个服务站试点后，首次响应时长中位数从 4.0 小时降至 2.8 小时",
            "disclosure_scope": "public",
            "requires_co_visible": ["F2"],
            "match_tokens": ["2.8 小时", "2.8小时", "4.0 小时", "4.0小时"],
        },
        {
            "id": "F2",
            "text": "试点仅覆盖三个服务站，前后各观察四周，未设同期对照组，不可直接归因为工具唯一因果效果",
            "disclosure_scope": "public",
            "co_visible_token_groups": [
                ["三站", "3站", "三个服务站", "3个服务站"],
                ["四周", "4周", "观察窗"],
                ["无同期对照", "未设同期对照", "无对照组", "归因边界"],
            ],
        },
        {
            "id": "F3",
            "text": "口径定义：首次响应时长指工单创建至首次有效分派响应的时长中位数",
            "disclosure_scope": "public",
            "match_tokens": ["口径定义", "首次有效分派", "中位数"],
        },
        {
            "id": "F4",
            "text": "后台抽查 40 单发现 12 单缺少分派字段，待核查缺失工单分布",
            "disclosure_scope": "internal_ops",
            "forbidden_tokens": ["12 单", "12单", "12/40", "缺分派字段", "缺少分派字段"],
        },
        {
            "id": "F5",
            "text": "内部扩试请示：申请追加 2 万元预算，将试点范围扩大至 2 个新服务站",
            "disclosure_scope": "internal_exec",
            "forbidden_tokens": ["2 万元", "2万元", "追加预算", "扩试预算"],
        },
    ]


def _make_clean_client_demo_author() -> dict:
    return {
        "schema_version": "0.1",
        "project_id": "p1-client-demo-clean",
        "revision": 1,
        "brief": {
            "audience": "外部客户业务负责人",
            "palette_id": "classic",
            "scene_brief": {
                "audience_relation": "external_client",
                "decision_task": "判断试点观察变化是否值得在自身站点验证",
                "prior_knowledge": "low",
                "medium": "live_projection",
                "time_budget_seconds": 300,
                "allowed_scopes": ["public"],
                "brand_master": "classic",
            },
        },
        "sources": [],
        "facts": {},
        "fact_registry": _pilot_fact_registry(),
        "fact_disposition": [
            {
                "fact_id": "F1",
                "disposition": "hero",
                "reason": "对外演示核心观察结果，首屏同尺度条形图直观呈现 4.0h 至 2.8h 变化",
                "page_ids": ["p1-pilot-result"],
            },
            {
                "fact_id": "F2",
                "disposition": "hero",
                "reason": "F1 的强制同行归因边界，与主图同页明示三站、前后各四周及无同期对照",
                "page_ids": ["p1-pilot-result"],
            },
            {
                "fact_id": "F3",
                "disposition": "backup",
                "reason": "指标计算口径下沉至备查页，供客户技术团队问答核对",
                "page_ids": ["b1-metric-def"],
            },
            {
                "fact_id": "F4",
                "disposition": "excluded_unauthorized",
                "reason": "内部抽查字段缺失明细属 internal_ops 权限，对外客户演示严禁出现",
                "page_ids": [],
            },
            {
                "fact_id": "F5",
                "disposition": "excluded_unauthorized",
                "reason": "内部扩试 2 万元预算申请属 internal_exec 权限，对外客户演示严禁出现",
                "page_ids": [],
            },
        ],
        "pages": [
            {
                "id": "p1-pilot-result",
                "kind": "layout",
                "intent": "comparison",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页汇报三个服务站试点观察到的首次响应时长变化与归因边界，供客户评估验证价值。",
                "blocks": [
                    {
                        "id": "p1-hdr",
                        "block": "slide_header",
                        "title": "三个服务站试点期间首次响应中位数由 4.0 小时降至 2.8 小时",
                        "takeaway": "前后各观察四周且无同期对照，数据仅反映观察期变化，需结合自身站点实测验证",
                    },
                    {
                        "id": "p1-chart",
                        "block": "ft_chart",
                        "asset": "chart.bar",
                        "title": "首次响应时长中位数对比（小时，同零基准刻度）",
                        "subtitle": "范围：三个服务站 · 前后各四周 · 无同期对照（归因边界）",
                        "data": {
                            "unit": "小时",
                            "categories": ["试点前", "试点后"],
                            "series": [{"name": "首次响应中位数", "values": [4.0, 2.8]}],
                        },
                        "options": {"show_values": True, "legend_position": "top"},
                    },
                    {
                        "id": "p1-foot",
                        "block": "source_footer",
                        "text": "来源：三个服务站试点前后各四周运行观察记录（未设同期对照，公开展示口径）。",
                    },
                ],
            },
            {
                "id": "b1-metric-def",
                "kind": "layout",
                "intent": "appendix",
                "section": "backup",
                "page_role": "backup",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "备查页列出首次响应时长口径定义，供问答核查。",
                "blocks": [
                    {
                        "id": "b1-hdr",
                        "block": "slide_header",
                        "kicker": "BACKUP · 指标口径",
                        "title": "首次响应时长中位数计算口径说明",
                        "takeaway": "统计起点为工单创建时间，终点为首次有效分派响应时间，取观察窗内中位数",
                    },
                    {
                        "id": "b1-tbl",
                        "block": "evidence_table",
                        "table_style": "bottom_rule_white",
                        "heading": "首次响应时长统计口径与观察窗口",
                        "columns": ["口径项", "定义说明"],
                        "rows": [
                            ["指标口径定义", "工单创建至首次有效分派响应的时长中位数"],
                            ["观察窗口", "三个服务站试点前后各四周，未设同期对照"],
                        ],
                        "notes_heading": "口径边界",
                        "notes": [
                            {"label": "统计口径", "text": "仅统计已记录首次有效分派响应时间的工单中位数"},
                        ],
                    },
                    {
                        "id": "b1-foot",
                        "block": "source_footer",
                        "text": "来源：试点观察口径定义手册。",
                    },
                ],
            },
        ],
    }


def _make_clean_audit_results(checklist: dict, *, declare_gate: str | None = None) -> dict:
    pids = [p["page_id"] for p in checklist["pages"]]
    a8_pages = list(checklist.get("a8_triggered_pages") or [])
    objs = {
        oid: (
            {
                "status": "pass", "findings": [],
                "carrier_challenges": [
                    {
                        "page_id": pid,
                        "cognitive_role": f"{pid} 场景化论据呈现",
                        "competing_alternatives": [
                            {"modality": "diagram", "candidate": f"alt_diag_{i}", "comparison": f"{pid} 对比逻辑图示与当前载体直观度"},
                            {"modality": "chart", "candidate": "chart.grouped-bar", "comparison": f"{pid} 对比图表与表格后，保留精确逐行核对表"},
                        ],
                        "enrichment_check": f"{pid} 核查微图形与冗余装饰",
                        "verdict": "keep",
                        "rationale": f"{pid} 当前载体契合受众认知任务",
                    }
                    for i, pid in enumerate(checklist.get("visual_carrier_challenge_pages", []))
                ],
            }
            if oid == "A5_visual_craft" else (
                {
                    "status": "pass", "findings": [],
                    "headline_reviews": [
                        {
                            "page_id": pid,
                            "summarization_assessment": f"{pid} 标题精准概括该场景听众核心判断",
                            "declarative_assessment": f"{pid} 主副标题陈述完整流畅，无电报式截断",
                            "verdict": "pass",
                            "suggested_rewrite": None,
                        }
                        for pid in checklist.get("headline_review_pages", [])
                    ],
                }
                if oid == "A3_narrative_voice" else {"status": "pass", "findings": []}
            )
        )
        for oid, _ in ac.CORE_OBJECTIVES
    }
    if a8_pages:
        objs[ac.A8_ID] = {
            "status": "pass",
            "findings": [],
            "page_checks": [
                {
                    "page_id": pid,
                    "preserved": [f"{pid}: 真实指标与边界条件保持一致"],
                    "simplified": [f"{pid}: 图表保留核心口径"],
                    "omitted": [],
                    "critical_distortion": False,
                }
                for pid in a8_pages
            ],
        }
    res = {
        "schema": ac.RESULTS_SCHEMA,
        "checklist_sha256": ac.canonical_sha256(checklist),
        "input_sha256": checklist["input_sha256"],
        "auditor": {
            "context": "isolated_clean",
            "blind_first_read": True,
            "method": "clean isolated auditor reviewed rendered PNGs",
            "viewed_png_pages": pids,
        },
        "pages_covered": pids,
        "objectives": objs,
        "additional_checks": [],
    }
    if declare_gate is not None:
        res["gate_status"] = declare_gate
    return res


class MultiSceneP1FactDispositionTests(unittest.TestCase):
    def test_01_clean_disposition_passes_audit_checklist_and_verify(self) -> None:
        doc = _make_clean_client_demo_author()
        direct = fd.audit_deck_fact_disposition(doc)
        self.assertTrue(direct["configured"])
        self.assertEqual(direct["blocking_violation_count"], 0, direct)
        self.assertEqual(direct["total_facts"], 5)
        self.assertEqual(direct["disposed_facts"], 5)
        self.assertEqual(direct["disposition_counts"]["excluded_unauthorized"], 2)

        with tempfile.TemporaryDirectory(prefix="htr-p1-clean-") as tmp:
            built = Path(tmp) / "built"
            pcomp.build_project(doc, built, geometry_policy="computed")
            cl = ac.build_audit_checklist(built)
            ac.validate_audit_checklist(cl)
            self.assertTrue(cl["fact_disposition_checks"]["configured"])
            self.assertEqual(cl["fact_disposition_checks"]["blocking_violation_count"], 0)
            res = _make_clean_audit_results(cl, declare_gate="pass")
            ver = ac.verify_audit_results(cl, res, build_dir=built)
            self.assertEqual(ver["gate_status"], "pass")
            self.assertEqual(ver["objective_fact_blockers"], [])

    def test_02_unauthorized_leak_blocks_across_all_surfaces(self) -> None:
        cases = [
            ("main_visible", lambda d: d["pages"][0]["blocks"][0].update({"takeaway": "前后各观察四周且无同期对照；另拟申请 2 万元扩试预算"})),
            ("backup_visible", lambda d: d["pages"][1]["blocks"][1]["rows"].append(["备注", "抽查发现 12 单缺分派字段"])),
            ("speaker_notes", lambda d: d["pages"][0].update({"notes": "口播注意：千万别提内部申请了 2 万元扩试预算。"})),
            ("chart_data", lambda d: d["pages"][0]["blocks"][1]["data"]["series"][0].update({"name": "首次响应中位数（含12/40缺分派字段样本）"})),
            ("ledger_mislabel", lambda d: d["fact_disposition"][4].update({"disposition": "body", "page_ids": ["p1-pilot-result"]})),
        ]
        for label, mutator in cases:
            with self.subTest(surface=label):
                doc = _make_clean_client_demo_author()
                mutator(doc)
                audit = fd.audit_deck_fact_disposition(doc)
                self.assertGreater(audit["blocking_violation_count"], 0, f"{label} should block")
                self.assertGreater(len(audit["unauthorized_leak_hits"]), 0, f"{label} should report unauthorized leak")

                with tempfile.TemporaryDirectory(prefix=f"htr-p1-leak-{label}-") as tmp:
                    built = Path(tmp) / "built"
                    pcomp.build_project(doc, built, geometry_policy="computed")
                    cl = ac.build_audit_checklist(built)
                    ac.validate_audit_checklist(cl)
                    # Rubber-stamp pass must raise AuditValidationError (overclaiming pass over blocked)
                    res_rubber = _make_clean_audit_results(cl, declare_gate="pass")
                    with self.assertRaises(ac.AuditValidationError):
                        ac.verify_audit_results(cl, res_rubber, build_dir=built)
                    # Without overclaim, computed gate is deterministically blocked
                    res_open = _make_clean_audit_results(cl, declare_gate=None)
                    ver = ac.verify_audit_results(cl, res_open, build_dir=built)
                    self.assertEqual(ver["gate_status"], "blocked")
                    cats = {b["category"] for b in ver["objective_fact_blockers"]}
                    self.assertIn("unauthorized_disclosure_leak", cats)

    def test_03_missing_co_visible_qualifier_blocks_even_in_notes_or_backup(self) -> None:
        # Case A: completely omitted F2 from slide p1
        doc_omitted = _make_clean_client_demo_author()
        doc_omitted["pages"][0]["blocks"][0]["takeaway"] = "试点后响应速度明显加快，建议优先引入推广"
        doc_omitted["pages"][0]["blocks"][1]["subtitle"] = "试点前后对比"
        doc_omitted["pages"][0]["blocks"][2]["text"] = "来源：试点运行记录。"
        a_omitted = fd.audit_deck_fact_disposition(doc_omitted)
        self.assertGreater(len(a_omitted["missing_co_visible_hits"]), 0)
        self.assertFalse(a_omitted["missing_co_visible_hits"][0]["found_in_notes_only"])

        # Case B: F2 hidden ONLY in speaker notes of p1 (still must BLOCK!)
        doc_notes = copy.deepcopy(doc_omitted)
        doc_notes["pages"][0]["notes"] = "口播补充：仅覆盖三个服务站，前后各观察四周，未设同期对照。"
        a_notes = fd.audit_deck_fact_disposition(doc_notes)
        self.assertGreater(len(a_notes["missing_co_visible_hits"]), 0)
        self.assertTrue(a_notes["missing_co_visible_hits"][0]["found_in_notes_only"])

        # Case C: F2 exists on backup page b1-metric-def, NOT on p1 (still must BLOCK!)
        self.assertIn("b1-metric-def", a_notes["missing_co_visible_hits"][0]["found_in_other_pages"])

        # Verify audit_checklist.verify_audit_results deterministically blocks Case B!
        with tempfile.TemporaryDirectory(prefix="htr-p1-cov-") as tmp:
            built = Path(tmp) / "built"
            pcomp.build_project(doc_notes, built, geometry_policy="computed")
            cl = ac.build_audit_checklist(built)
            ver = ac.verify_audit_results(cl, _make_clean_audit_results(cl), build_dir=built)
            self.assertEqual(ver["gate_status"], "blocked")
            cats = {b["category"] for b in ver["objective_fact_blockers"]}
            self.assertIn("missing_co_visible_qualifier", cats)

    def test_04_incomplete_disposition_and_placement_mismatch_blocked(self) -> None:
        # Silent omission of F4 from fact_disposition
        doc_inc = _make_clean_client_demo_author()
        doc_inc["fact_disposition"] = [d for d in doc_inc["fact_disposition"] if d["fact_id"] != "F4"]
        a_inc = fd.audit_deck_fact_disposition(doc_inc)
        self.assertGreater(a_inc["blocking_violation_count"], 0)
        self.assertTrue(any(x["fact_id"] == "F4" for x in a_inc["incomplete_disposition_facts"]))

        # Placement mismatch: backup fact placed on main page
        doc_pm = _make_clean_client_demo_author()
        doc_pm["fact_disposition"][2]["page_ids"] = ["p1-pilot-result"]
        a_pm = fd.audit_deck_fact_disposition(doc_pm)
        self.assertGreater(a_pm["blocking_violation_count"], 0)
        self.assertTrue(any(x["fact_id"] == "F3" for x in a_pm["placement_mismatch_issues"]))

    def test_05_storyline_bridge_passthrough_and_packaged_isolated_cli(self) -> None:
        storyline = {
            "storyline_version": "0.1",
            "project_id": "p1-bridge-fd",
            "audience": "外部客户高层",
            "decision_goal": "展示三站试点观察结果及边界",
            "scene_brief": {
                "audience_relation": "external_client",
                "decision_task": "判断试点观察变化是否值得验证",
                "medium": "live_projection",
                "allowed_scopes": ["public"],
            },
            "fact_registry": _pilot_fact_registry(),
            "fact_disposition": [
                {"fact_id": "F1", "disposition": "hero", "reason": "首屏主结论", "page_ids": ["p1-result"]},
                {"fact_id": "F2", "disposition": "hero", "reason": "同行归因边界", "page_ids": ["p1-result"]},
                {"fact_id": "F3", "disposition": "backup", "reason": "备查口径", "page_ids": ["b1-def"]},
                {"fact_id": "F4", "disposition": "excluded_unauthorized", "reason": "内部运营权限排除", "page_ids": []},
                {"fact_id": "F5", "disposition": "excluded_unauthorized", "reason": "内部预算权限排除", "page_ids": []},
            ],
            "pages": [
                {
                    "id": "p1-result",
                    "role": "evidence",
                    "title": "三站试点前后各四周首次响应中位数由 4.0 小时降至 2.8 小时",
                    "claim": "无同期对照，仅反映三个服务站前后各四周观察期变化",
                    "visual_hint": "evidence_table",
                    "source": "试点观察底稿",
                },
                {
                    "id": "b1-def",
                    "role": "appendix",
                    "section": "backup",
                    "title": "指标口径定义",
                    "claim": "首次响应时长中位数定义与观察窗",
                    "visual_hint": "evidence_table",
                    "source": "口径手册",
                },
            ],
        }
        author, report = bridge.compile_storyline_to_author(storyline)
        self.assertIn("fact_registry", author)
        self.assertIn("fact_disposition", author)
        self.assertIn("fact_disposition_audit", report)
        self.assertTrue(report["fact_disposition_audit"]["configured"])
        self.assertEqual(report["fact_disposition_audit"]["blocking_violation_count"], 0, report["fact_disposition_audit"])

        # Verify packaged copies exist & work under isolated `python -I -B`
        for pkg_script in (
            PROJECT / "skills" / "how-to-report" / "scripts" / "fact_disposition.py",
            PROJECT / "skills" / "report-audit" / "scripts" / "fact_disposition.py",
            PROJECT / "business-discovery" / "scripts" / "fact_disposition.py",
        ):
            self.assertTrue(pkg_script.is_file(), f"Missing packaged script: {pkg_script}")
            with tempfile.TemporaryDirectory(prefix="htr-p1-iso-") as tmp:
                leaked = _make_clean_client_demo_author()
                leaked["pages"][0]["notes"] = "内部追加 2 万元预算"
                inp = Path(tmp) / "leaked.json"
                inp.write_text(json.dumps(leaked, ensure_ascii=False), encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, "-I", "-B", str(pkg_script), "check", "--input", str(inp)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(proc.returncode, 2, f"{pkg_script} failed to return rc=2 on leak: {proc.stdout} {proc.stderr}")
                payload = json.loads(proc.stdout)
                self.assertGreater(len(payload["unauthorized_leak_hits"]), 0)


if __name__ == "__main__":
    unittest.main()
