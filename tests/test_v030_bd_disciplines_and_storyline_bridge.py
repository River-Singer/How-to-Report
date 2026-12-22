"""v0.30 regression tests: 13 BD multi-discipline lenses, discovery search CLI,
cross-discipline visual routing, and executable storyline.json -> page.blocks bridge."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SRC = PROJECT / "skill-src"
HTR_ENGINE = PROJECT / "skills" / "how-to-report" / "scripts" / "report_engine.py"
BD_CONTEXT = PROJECT / "business-discovery" / "scripts" / "discovery_context.py"


def _run(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(script), *args],
        cwd=str(cwd or PROJECT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class V030BDDisciplinesAndStorylineBridgeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="htr-v030-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_all_13_bd_disciplines_registered_searchable_and_loadable(self):
        expected_ids = [
            "discipline-lenses-index",
            "discipline-philosophy-science-value",
            "discipline-logic-fallacies",
            "discipline-operations-research",
            "discipline-game-theory",
            "discipline-economics-behavioral",
            "discipline-sociology-org",
            "discipline-marxist-deepening",
            "discipline-mao-methodology",
            "discipline-accounting-financial",
            "discipline-statistics-causality",
            "discipline-humanities-context",
            "discipline-argumentative-writing",
            "discipline-executive-reporting",
        ]
        res_inspect = _run(BD_CONTEXT, "inspect")
        self.assertEqual(res_inspect.returncode, 0, res_inspect.stderr)
        inspected = json.loads(res_inspect.stdout)
        self.assertTrue(inspected["valid"])
        for uid in expected_ids:
            self.assertIn(uid, inspected["loaded_ids"])
            res_load = _run(BD_CONTEXT, "load", "--id", uid)
            self.assertEqual(res_load.returncode, 0, f"{uid}: {res_load.stderr}")
            self.assertLessEqual(len(res_load.stdout), 24000)

        queries = [
            ("瓶颈 排队", "discipline-operations-research"),
            ("博弈 纳什 激励相容", "discipline-game-theory"),
            ("辛普森 均值 因果", "discipline-statistics-causality"),
            ("三表 现金流 杜邦", "discipline-accounting-financial"),
            ("松耦合 制度同构", "discipline-sociology-org"),
            ("破立 最强反方 议论文", "discipline-argumentative-writing"),
            ("解剖麻雀 弹钢琴", "discipline-mao-methodology"),
            ("路径依赖 伦理 人文", "discipline-humanities-context"),
        ]
        for q, expected in queries:
            with self.subTest(query=q):
                res = _run(BD_CONTEXT, "search", "--query", q, "--limit", "3")
                self.assertEqual(res.returncode, 0, res.stderr)
                data = json.loads(res.stdout)
                self.assertGreaterEqual(data["count"], 1)
                self.assertEqual(data["matches"][0]["id"], expected)

    def test_visual_router_maps_cross_discipline_reasoning_signals(self):
        cases = [
            ("各部门激励策略组合与纳什收益矩阵", "ui.value_matrix", None),
            ("关键路径 CPM 与基线延期赶工权衡", "ui.gantt_roadmap", None),
            ("利润表到经营现金流三表钩稽增减桥", "ui.budget_bridge", None),
            ("耗时分布均值陷阱与 P95 长尾分位箱线图", "ui.ft_chart", "chart.boxplot"),
            ("辛普森悖论分层前后对比反转", "ui.ft_chart", "chart.slope"),
            ("As-Is 与 To-Be 假设测算及最强反方钢人立靶拆驳", "ui.as_is_to_be", None),
        ]
        for intent, exp_target, exp_asset in cases:
            with self.subTest(intent=intent):
                res = _run(HTR_ENGINE, "route", "--intent", intent)
                self.assertEqual(res.returncode, 0, res.stderr)
                prim = json.loads(res.stdout)["primary_recommendation"]
                self.assertEqual(prim["target"], exp_target)
                if exp_asset:
                    self.assertEqual(prim["ft_asset"], exp_asset)

    def test_storyline_audit_catches_weak_thinking_before_ppt(self):
        weak = {
            "storyline_version": "0.1",
            "project_id": "weak-storyline",
            "deck_kind": "decision",
            "pages": [
                {"id": "p1", "role": "summary", "title": "项目情况介绍"},
                {"id": "p2", "role": "argument", "title": "推进安排", "claim": "推进安排"},
                {"id": "p3", "role": "plan", "title": "后续工作", "claim": "继续做好相关工作"},
            ],
        }
        sl_path = self.root / "weak.json"
        sl_path.write_text(json.dumps(weak, ensure_ascii=False, indent=2), encoding="utf-8")
        res = _run(HTR_ENGINE, "route", "--storyline", str(sl_path), cwd=self.root)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        codes = {w["code"] for w in data["storyline_audit"]["warnings"]}
        self.assertIn("missing_decision_goal", codes)
        self.assertIn("missing_claim_takeaway", codes)
        self.assertIn("claim_repeats_title", codes)
        self.assertIn("missing_source_grounding", codes)
        self.assertIn("missing_decision_page", codes)
        # Per 2026-12-22 user policy, counterargument/rebuttal is pre-writing reasoning only and not forced onto PPT slides
        self.assertNotIn("missing_counter_argument_or_debate", codes)

    def _check_example_build(self, storyline, receipt, author, built, pptx):
        expected = [p["id"] for p in storyline["pages"] if p["role"] not in {"cover", "ending"}]
        self.assertEqual(receipt["example_pages"], expected)
        self.assertEqual(receipt["supplied_pages"], [])
        cl = json.loads((built / "validation/audit-checklist.json").read_text(encoding="utf-8"))
        pages = zip(storyline["pages"], author["pages"], cl["pages"], strict=True)
        with ZipFile(pptx) as deck:
            for i, (request, draft, reviewed) in enumerate(pages, 1):
                self.assertEqual(reviewed["page_id"], request["id"])
                self.assertLessEqual(reviewed["copy_review"]["rendered_pptx_chars"], 200)
                native = ET.fromstring(deck.read(f"ppt/slides/slide{i}.xml"))
                text = "".join("".join(t.text or "" for t in native.iterfind(".//{*}t")).split())
                self.assertIn("".join(request["title"].split()), text)
                if request["id"] not in expected:
                    self.assertNotIn("图中内容为示例", text)
                    continue
                header, _, footer = draft["blocks"]
                self.assertEqual(header["takeaway"], request["claim"])
                self.assertEqual(footer["text"], "来源：" + request["source"])
                self.assertEqual(footer["right_text"], "图中内容为示例")
                for field in (request["claim"], request["source"], footer["right_text"]):
                    self.assertIn("".join(field.split()), text)
                if request["role"] in {"debate", "decision"}:
                    for unrelated in ("重名卡核验", "例外白名单复核", "华东客户并表", "旧PLC"):
                        self.assertNotIn(unrelated, text)

    def test_ending_actions_keep_all_rows_or_fail_before_draft(self):
        actions = [{"action": f"核查记录{i}", "owner": f"小组{i}", "date": f"12月{20+i}日"} for i in range(5)]
        story = self.root / "story.json"
        author = self.root / "author.json"
        report = self.root / "plan.json"

        def draft(rows, **fields):
            ending = {"id": "end", "role": "ending", "title": "近期行动安排", "actions": rows, **fields}
            data = json.dumps({"project_id": "closing", "pages": [ending]}).encode()
            story.write_bytes(data)
            result = _run(HTR_ENGINE, "draft", "--storyline", str(story), "--output", str(author),
                          "--report", str(report), cwd=self.root)
            self.assertEqual(story.read_bytes(), data)
            return result

        for rows, options in ((actions[:4], {}), (actions, {}), ([actions[0], None], {}),
                              (actions[:1], {"brand_closing": True})):
            with self.subTest(rows=rows, options=options):
                result = draft(rows, **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("actions", result.stderr)
                self.assertIn("end", result.stderr)
                self.assertFalse(author.exists())
                self.assertFalse(report.exists())
                if len(rows) > 3:
                    self.assertIn("capacity 3", result.stderr)
                    route = _run(HTR_ENGINE, "route", "--storyline", str(story), cwd=self.root)
                    self.assertNotEqual(route.returncode, 0)
                    self.assertFalse(json.loads(route.stdout)["storyline_audit"]["valid"])

        result = draft(actions[:3])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["example_pages"], [])
        page = json.loads(author.read_text(encoding="utf-8"))["pages"][0]
        self.assertEqual(page["blocks"][0]["content"]["actions"], actions[:3])
        measured = _run(HTR_ENGINE, "measure", "--input", str(author), cwd=self.root)
        self.assertEqual(measured.returncode, 0, measured.stdout + measured.stderr)

        # Read the chosen template's slots, including a smaller limit than its schema.
        catalog_path = Path("templates/page-catalog.json")
        catalog = json.loads((HTR_ENGINE.parents[1] / "assets/templates/business-blue-v1" / catalog_path)
                             .read_text(encoding="utf-8"))
        catalog["families"]["ending"]["variants"]["actions"]["capacity"] = 2
        (self.root / catalog_path).parent.mkdir()
        (self.root / catalog_path).write_text(json.dumps(catalog), encoding="utf-8")
        for args in (("route",), ("draft", "--output", "custom.json")):
            result = _run(HTR_ENGINE, "--template", str(self.root), *args, "--storyline", str(story), cwd=self.root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("capacity 2", result.stdout + result.stderr)
            self.assertFalse((self.root / "custom.json").exists())

        # A larger external catalog cannot expand the immutable bundled prototype.
        ending = catalog["families"]["ending"]
        ending["variants"]["actions"]["capacity"] = 5
        ending["content_schema"]["properties"]["actions"]["maxItems"] = 5
        (self.root / catalog_path).write_text(json.dumps(catalog), encoding="utf-8")
        data = json.loads(story.read_bytes())
        data["pages"][0]["actions"] = actions
        story.write_text(json.dumps(data), encoding="utf-8")
        result = _run(HTR_ENGINE, "--template", str(self.root), "draft", "--storyline", str(story),
                      "--output", "custom.json", cwd=self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("capacity 3", result.stderr)
        self.assertFalse((self.root / "custom.json").exists())

    def test_storyline_template_compiles_measures_and_builds_for_audience(self):
        sl = self.root / "storyline.json"
        au = self.root / "author.json"
        rp = self.root / "bridge.json"
        bt = self.root / "built"
        px = self.root / "report.pptx"

        r1 = _run(HTR_ENGINE, "draft", "--storyline-template", "--output", str(sl), cwd=self.root)
        self.assertEqual(r1.returncode, 0, r1.stderr)

        r2 = _run(HTR_ENGINE, "route", "--storyline", str(sl), cwd=self.root)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        planned = json.loads(r2.stdout)
        self.assertEqual(planned["storyline_audit"]["warnings"], [])
        self.assertEqual(planned["deck_visual_summary"]["consecutive_repeats"], [])
        self.assertEqual(planned["deck_visual_summary"]["visual_variety_ratio"], 1.0)

        r3 = _run(HTR_ENGINE, "draft", "--storyline", str(sl), "--output", str(au), "--report", str(rp), cwd=self.root)
        self.assertEqual(r3.returncode, 0, r3.stderr)
        self.assertTrue(rp.is_file())

        r4 = _run(HTR_ENGINE, "measure", "--input", str(au), cwd=self.root)
        self.assertEqual(r4.returncode, 0, r4.stderr)
        self.assertTrue(json.loads(r4.stdout)["valid"])

        r5 = _run(HTR_ENGINE, "build", "--for-audience", "--input", str(au), "--output", str(bt), "--pptx", str(px), cwd=self.root)
        self.assertEqual(r5.returncode, 0, r5.stderr)
        storyline = json.loads(sl.read_text(encoding="utf-8"))
        receipt = json.loads(r3.stdout)
        self.assertEqual(json.loads(rp.read_text(encoding="utf-8"))["example_pages"], planned["example_pages"])
        self._check_example_build(storyline, receipt, json.loads(au.read_text(encoding="utf-8")), bt, px)
        cb = json.loads(r5.stdout)["copy_budget"]
        self.assertEqual(cb["visual_flagged_pages"], [])
        self.assertEqual(cb["accent_color_abuse_pages"], [])
        self.assertEqual(cb["layout_crushed_pages"], [])
        self.assertEqual(cb["deck_visual_flags"], [])
        self.assertEqual(cb["visual_variety_score"], 1.0)

    def test_auto_routed_storyline_prevents_monotony_and_builds_cleanly(self):
        sl_doc = {
            "storyline_version": "0.1",
            "project_id": "v030-auto-bridge",
            "audience": "经营班子",
            "decision_goal": "今日拍板应收回款闸门与跨部门工单改造方案",
            "deck_kind": "decision",
            "pages": [
                {"id": "cover", "role": "cover", "title": "Q4 现金流与交付瓶颈诊断", "topic": "穿透利润与现金背离", "subtitle": "经营班子决策汇报", "department": "运营与财务联合组", "date": "2026-12-06"},
                {"id": "p2-cash", "role": "diagnosis", "kicker": "会计三表穿透", "title": "利润与现金流增减桥", "claim": "账面净利增 1,200 万但经营现金流降 680 万，主因应收账期拉长占款", "logic_relation": "利润表到经营现金流三表钩稽增减瀑布桥", "evidence_summary": "按财务三表口径核对权责利润与现金回款差额。", "source": "财务部 2026-Q3 试算平衡表"},
                {"id": "p3-or", "role": "diagnosis", "kicker": "运筹瓶颈定位", "title": "跨月关键路径与延期", "claim": "审批岗利用率达 96% 触发排队暴增，导致核心交付关键路径滞后 12 天", "logic_relation": "关键路径 CPM 排期与基线延期依赖甘特图", "evidence_summary": "基于近 90 天审批工单时间戳还原排队与浮动时间。", "source": "ITSM 工单与排期台账"},
                {"id": "p4-soc", "role": "argument", "kicker": "组织权责交接", "title": "四部门跨阶段交接流", "claim": "制度要求 3 日反馈但跨部门松耦合空转，须重建销售/交付/财务/法务交接泳道", "logic_relation": "四部门五阶段跨层级权责交接泳道图", "evidence_summary": "抽样复核 40 笔延期合同的实际交接节点。", "source": "合同履约抽样核查底稿"},
                {"id": "p5-debate", "role": "debate", "kicker": "方案辩论", "title": "信用闸门假设与拆驳", "claim": "上线前置信用闸门预计可回收 450 万现金，且对老客户设白名单防误伤", "logic_relation": "As-Is 与 To-Be 假设测算及最强反方钢人立靶拆驳", "evidence_summary": "同口径测算信用闸门对回款与成单率的双向影响。", "counter_argument": "反方质疑：加闸门是否错杀旺季成单？拆驳：仅拦截逾期超 60 天且无担保订单。", "source": "经营测算底稿"},
                {"id": "p6-ask", "role": "decision", "kicker": "提请决策", "title": "今日需拍板两项机制", "claim": "今日确定信用闸门与跨部门 3 日反馈分工，守住年底现金流底线", "logic_relation": "四要件决策拍板与跨部门协调支持", "evidence_summary": "明确互斥选项 A/B、不决影响、有权决策方及截止时点。", "source": "经营班子审议口径"},
            ],
        }
        sl = self.root / "auto-sl.json"
        au = self.root / "auto-author.json"
        bt = self.root / "auto-built"
        px = self.root / "auto.pptx"
        sl.write_text(json.dumps(sl_doc, ensure_ascii=False, indent=2), encoding="utf-8")

        r1 = _run(HTR_ENGINE, "draft", "--storyline", str(sl), "--output", str(au), cwd=self.root)
        self.assertEqual(r1.returncode, 0, r1.stderr)
        res = json.loads(r1.stdout)
        self.assertEqual(res["deck_visual_summary"]["consecutive_repeats"], [])
        self.assertGreaterEqual(res["deck_visual_summary"]["visual_variety_ratio"], 0.8)
        self.assertEqual(res["storyline_audit"]["warnings"], [])

        # Confirm speaker notes contain oral substance, zero layout meta-commentary
        authored = json.loads(au.read_text(encoding="utf-8"))
        for pg in authored["pages"]:
            self.assertNotIn("61%", pg.get("notes", ""))
            self.assertNotIn("page.blocks", pg.get("notes", ""))

        r2 = _run(HTR_ENGINE, "build", "--for-audience", "--input", str(au), "--output", str(bt), "--pptx", str(px), cwd=self.root)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        cb = json.loads(r2.stdout)["copy_budget"]
        self.assertEqual(cb["visual_flagged_pages"], [])
        self.assertEqual(cb["accent_color_abuse_pages"], [])
        self.assertEqual(cb["layout_crushed_pages"], [])
        self.assertEqual(cb["deck_visual_flags"], [])
        self._check_example_build(sl_doc, res, authored, bt, px)

    def test_supplied_pair_preserves_data_and_has_no_example_notice_in_mixed_draft(self):
        items = [
            {"id": "data", "block": "composition_bar", "focus_role": "context", "unit": "笔",
             "parts": [{"label": "通过复核", "value": 8}, {"label": "待补材料", "value": 6}]},
            {"id": "paths", "block": "fork_paths", "focus_role": "focal",
             "source": {"label": "待补材料", "value": 6, "unit": "笔"},
             "paths": [{"title": "补齐材料", "tone": "recommend", "points": ["登记复核"], "outcome": "重新评估"},
                       {"title": "材料缺失", "tone": "risk", "points": ["核查缺口"], "outcome": "暂缓受理"}]},
        ]
        pages = [
            {"id": "actual", "role": "diagnosis", "title": "复核结论", "claim": "合成台账的 14 项记录中已有 8 项复核通过",
             "source": "台账快照", "blocks": [{"block": "auto_layout", "id": "pair", "items": items}]},
            {"id": "placeholder", "role": "debate", "title": "方案比较", "claim": "需比较期限和投入",
             "source": "方案底稿", "visual_hint": "as_is_to_be"},
        ]
        story = {"storyline_version": "0.1", "project_id": "paired", "audience": "部门",
                 "decision_goal": "复核改造", "pages": pages}
        (self.root / "mixed.json").write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
        result = _run(HTR_ENGINE, "draft", "--storyline", "mixed.json", "--output", "author.json", cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt["supplied_pages"], ["actual"])
        self.assertEqual(receipt["example_pages"], ["placeholder"])
        actual, example = json.loads((self.root / "author.json").read_text(encoding="utf-8"))["pages"]
        self.assertEqual(actual["blocks"][1]["items"], items)
        self.assertNotIn("right_text", actual["blocks"][-1])
        self.assertEqual(example["blocks"][-1]["right_text"], "图中内容为示例")

    def test_upgraded_draft_init_passes_for_audience_without_text_wall(self):
        au = self.root / "init.json"
        bt = self.root / "init-built"
        px = self.root / "init.pptx"
        r1 = _run(HTR_ENGINE, "draft", "--init", "--output", str(au), cwd=self.root)
        self.assertEqual(r1.returncode, 0, r1.stderr)
        d1 = json.loads(r1.stdout)
        self.assertEqual(d1["page_count"], 1)
        r2 = _run(HTR_ENGINE, "build", "--for-audience", "--input", str(au), "--output", str(bt), "--pptx", str(px), cwd=self.root)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        cb = json.loads(r2.stdout)["copy_budget"]
        self.assertEqual(cb["visual_flagged_pages"], [])
        self.assertEqual(cb["layout_crushed_pages"], [])


if __name__ == "__main__":
    unittest.main()
