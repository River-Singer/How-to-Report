"""Tests for Whole-vs-Part dual-topology focus hierarchy, 33-block logic semantics, and focus_flags lint."""
from __future__ import annotations

import importlib.util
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
OWN = SRC / "how-to-report"
SHARED = SRC / "shared"
SCRIPTS = OWN / "scripts"
ENGINE = SCRIPTS / "report_engine.py"

sys.path[:0] = [str(SCRIPTS), str(SHARED / "scripts")]

import ppt_runtime  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget, page_focus_review  # noqa: E402
from presentation_library import profile_identity  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS, lower_ui_block, ui_block_catalog  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"

SPEC = importlib.util.spec_from_file_location("focus_packager", PROJECT / "tools" / "package_skills.py")
packager = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packager)


def _run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(ENGINE), *args],
        cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
    )


def _links_of(path: Path, skill: str, relative: str) -> set:
    text = path.read_text(encoding="utf-8-sig")
    return {packager.local_target(skill, relative, link) for link in packager.markdown_links(text)} - {None}


class FocusHierarchyAndSemanticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="htr-focus-sem-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def _base_doc(self, project_id: str, pages: list[dict]) -> dict:
        return {
            "schema_version": "0.1",
            "project_id": project_id,
            "revision": 1,
            "brief": {"audience": "经营班子", "design_profile": profile_identity(), "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": pages,
        }

    # ------------------------------------------------------------------
    # 1. All 39 UI Blocks Carry Rich Logic Semantics & Discoverable via --logic
    # ------------------------------------------------------------------
    def test_all_33_blocks_expose_logic_semantics_and_discover_logic_filter(self):
        catalog = ui_block_catalog()
        self.assertGreaterEqual(len(catalog), 71)
        for rec in catalog:
            with self.subTest(block=rec["id"]):
                self.assertTrue(isinstance(rec.get("logic_relation"), str) and rec["logic_relation"].strip())
                self.assertTrue(isinstance(rec.get("when_to_use"), list) and len(rec["when_to_use"]) >= 1)
                self.assertTrue(isinstance(rec.get("when_not_to_use"), list) and len(rec["when_not_to_use"]) >= 1)
                self.assertTrue(isinstance(rec.get("pair_with"), list) and len(rec["pair_with"]) >= 1)
                self.assertTrue(isinstance(rec.get("focus_cue"), str) and rec["focus_cue"].strip())
                self.assertIn("focus_role", rec["optional_fields"])
                self.assertIn("focus_tag", rec["optional_fields"])

        # CLI discover --logic filters accurately by logic relation / use-case keywords
        for kw, expected_id in (("因果", "ui.fork_paths"), ("延期", "ui.gantt_roadmap"), ("闸门", "ui.decision_tree")):
            res = _run_cli("discover", "--logic", kw, cwd=self.root)
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            ids = {b["id"] for b in payload["ui_blocks"]}
            self.assertIn(expected_id, ids, f"discover --logic {kw!r} missed {expected_id}")
            self.assertTrue(all("logic_relation" in b for b in payload["ui_blocks"]))

        # Detailed discover returns full semantics
        res_detail = _run_cli("discover", "ui.house_pillars", cwd=self.root)
        self.assertEqual(res_detail.returncode, 0, res_detail.stderr)
        detail = json.loads(res_detail.stdout)
        self.assertIn("战略屋", detail["logic_relation"])
        self.assertTrue(detail["when_to_use"] and detail["when_not_to_use"] and detail["pair_with"])

    # ------------------------------------------------------------------
    # 2. Whole-vs-Part Dual-Topology Split (focal/context + narrow auto-vertical)
    # ------------------------------------------------------------------
    def test_four_dual_topology_patterns_build_native_shapes_with_zero_flags(self):
        doc = self._base_doc("dual-topo-4patterns", [
            # Pattern 1: Narrow vertical composition_bar (context) + fork_paths (focal)
            {
                "id": "p1-comp-fork", "kind": "layout",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "协议改造占三成却是停机主要矛盾", "highlight": "主要矛盾"},
                    {"id": "sp1", "block": "split", "ratios": [1, 1.95], "column_gap": 24, "items": [
                        {"id": "c1", "block": "composition_bar", "focus_role": "context", "focus_tag": "全局定位",
                         "unit": "万", "total": 480,
                         "parts": [{"label": "边缘网关", "value": 160}, {"label": "协议改造", "value": 145, "tone": "focus"},
                                   {"label": "实施联调", "value": 110}, {"label": "备用金", "value": 65}]},
                        {"id": "f1", "block": "fork_paths", "focus_role": "focal", "focus_tag": "主要矛盾剖析",
                         "source": {"label": "2 台旧 PLC 协议封闭", "value": 145, "unit": "万"},
                         "paths": [
                             {"title": "路径 A｜硬改", "tone": "risk", "points": ["停产超 72 小时"], "outcome": "停机损失高"},
                             {"title": "路径 B｜旁路先验", "tone": "recommend", "tag": "建议", "points": ["10 日零停机验证"], "outcome": "风险锁在 25 万"},
                         ]},
                    ]},
                    {"id": "ft1", "block": "source_footer", "text": "来源：合成演示样例。"},
                ],
            },
            # Pattern 2: Narrow vertical status_track (context) + gantt_roadmap (focal)
            {
                "id": "p2-status-gantt", "kind": "layout",
                "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "六项五项受控，华东去重延期 16 天成唯一卡点"},
                    {"id": "sp2", "block": "split", "ratios": [1, 2.05], "column_gap": 24, "items": [
                        {"id": "c2", "block": "status_track", "focus_role": "context", "focus_tag": "全局盘面",
                         "summary": {"value": "5 / 6", "label": "事项受控"},
                         "items": [
                             {"label": "规范冻结", "status": "done"}, {"label": "主库建模", "status": "done"},
                             {"label": "华北清洗", "status": "done"}, {"label": "华中核对", "status": "active", "note": "80%"},
                             {"label": "联调准备", "status": "active"}, {"label": "华东去重", "status": "risk", "note": "+16天"},
                         ]},
                        {"id": "f2", "block": "gantt_roadmap", "focus_role": "focal", "focus_tag": "延期传导排期",
                         "start": "2026-01-01", "end": "2026-06-30", "status_date": "2026-03-20",
                         "tasks": [
                             {"id": "t1", "group": "一期", "name": "规范与主库", "start": "2026-01-05", "end": "2026-02-20", "progress": 100, "owner": "架构组"},
                             {"id": "t2", "group": "一期", "name": "华东去重", "start": "2026-02-15", "end": "2026-04-05", "baseline_end": "2026-03-20", "owner": "销售大区"},
                             {"id": "t3", "group": "二期", "name": "全量压测", "start": "2026-04-06", "end": "2026-05-20", "progress": 30, "owner": "IT 组", "tone": "focus"},
                             {"id": "t4", "group": "二期", "name": "ERP 割接", "milestone": True, "date": "2026-06-05", "owner": "项目组"},
                         ],
                         "dependencies": [{"from": "t2", "to": "t3"}, {"from": "t3", "to": "t4"}]},
                    ]},
                    {"id": "ft2", "block": "source_footer", "text": "来源：合成演示样例。"},
                ],
            },
            # Pattern 3: Focal architecture_frame + Context narrow decision_tree
            {
                "id": "p3-arch-gate", "kind": "layout",
                "blocks": [
                    {"id": "h3", "block": "slide_header", "title": "仅改造核心引擎层，上线须过双闸门"},
                    {"id": "sp3", "block": "split", "ratios": [1.5, 1], "column_gap": 24, "items": [
                        {"id": "f3", "block": "architecture_frame", "focus_role": "focal", "focus_tag": "改造主区",
                         "layers": [
                             {"name": "接入展示层", "modules": ["审批门户", "复核台"]},
                             {"name": "核心引擎层", "tone": "focus", "modules": ["去重哈希", "自动冻结"]},
                             {"name": "基础数据层", "modules": ["客户主库", "合同库"]},
                         ]},
                        {"id": "c3", "block": "decision_tree", "focus_role": "context", "focus_tag": "准入双闸门",
                         "root": {
                             "question": "压测零误拦？",
                             "yes": {"question": "灰度48h稳？", "yes": {"outcome": "全量切入", "tone": "recommend"}, "no": {"outcome": "3日调参"}},
                             "no": {"outcome": "旁路运行", "tone": "risk"},
                         }},
                    ]},
                    {"id": "ft3", "block": "source_footer", "text": "来源：合成演示样例。"},
                ],
            },
            # Pattern 4: Focal house_pillars + Context vertical interval_timeline
            {
                "id": "p4-house-tl", "kind": "layout",
                "blocks": [
                    {"id": "h4", "block": "slide_header", "title": "风控前置校验为主攻支柱，三项动作两周收口"},
                    {"id": "sp4", "block": "split", "ratios": [1.95, 1], "column_gap": 24, "items": [
                        {"id": "f4", "block": "house_pillars", "focus_role": "focal", "focus_tag": "结构主区",
                         "roof": {"title": "错扣率归零目标"},
                         "pillars": [
                             {"title": "主数据统一", "items": ["一码通编码"]},
                             {"title": "风控前置校验", "highlight": True, "items": ["去重哈希拦截"]},
                             {"title": "结算敏捷处置", "items": ["异常路由财务"]},
                         ],
                         "foundation": {"title": "统一主库支撑", "items": ["主库", "审计"]}},
                        {"id": "c4", "block": "interval_timeline", "focus_role": "context", "focus_tag": "下一步安排",
                         "events": [
                             {"offset": 0, "label": "本周四", "action": "定合并规则", "owner": "赞助人", "emphasis": True},
                             {"offset": 2, "label": "本周六", "action": "交例外清单", "owner": "销售大区"},
                             {"offset": 10, "label": "下下周三", "action": "切入校验", "owner": "IT 组"},
                         ]},
                    ]},
                    {"id": "ft4", "block": "source_footer", "text": "来源：合成演示样例。"},
                ],
            },
        ])

        author_path = self.root / "author.json"
        author_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        built_dir = self.root / "built"
        pptx_path = self.root / "dual.pptx"
        res = _run_cli("build", "--for-audience", "--input", str(author_path),
                       "--output", str(built_dir), "--geometry-policy", "computed",
                       "--pptx", str(pptx_path), cwd=self.root)
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertEqual(out["check_status"], "pass")
        self.assertEqual(out["copy_budget"]["over_limit_pages"], [])
        self.assertEqual(out["copy_budget"]["voice_flagged_pages"], [])
        self.assertEqual(out["copy_budget"]["focus_flagged_pages"], [])
        self.assertEqual(len(out["a8_triggered_pages"]), 4)

        # Verify every slide has >=2 native editable <p:grpSp> shape groups and zero raster <p:pic>
        with ZipFile(pptx_path) as zf:
            for idx in range(1, 5):
                xml = ET.fromstring(zf.read(f"ppt/slides/slide{idx}.xml"))
                self.assertGreaterEqual(len(xml.findall(f".//{{{NS_P}}}grpSp")), 2, f"slide {idx} missing dual grpSp")
                self.assertEqual(len(xml.findall(f".//{{{NS_P}}}pic")), 0, f"slide {idx} unexpectedly rasterized")

        # Verify executive top-anchored rhythm (<=22px below header rule, not ~62px centered dead space!)
        # and bottom-pinned footer (>=660px y) on Slide 4
        svg4 = ET.fromstring((built_dir / "svg_output/04_p4-house-tl.svg").read_text(encoding="utf-8"))
        ns_svg = "{http://www.w3.org/2000/svg}"
        rule_y = next(float(el.get("y")) + float(el.get("height", "0"))
                      for el in svg4.iter(f"{ns_svg}rect") if el.get("id") == "h4--rule")
        body_y = next(float(el.get("y"))
                      for el in svg4.iter(f"{ns_svg}rect") if el.get("id") == "f4--surface")
        foot_y = next(float(el.get("y"))
                      for el in svg4.iter(f"{ns_svg}text") if el.get("id") == "ft4")
        self.assertLessEqual(body_y - rule_y, 20.0, f"excessive top gap below header rule: {body_y - rule_y:.1f}px")
        self.assertGreaterEqual(body_y - rule_y, 12.0)
        self.assertGreaterEqual(foot_y, 660.0, "source_footer should stay pinned near the bottom")

        # Negative gate: invalid focus_role rejected
        with self.assertRaisesRegex(TemplateInputError, "focus_role"):
            lower_ui_block({**UI_BLOCKS["composition_bar"]["example"], "focus_role": "side"})

    def test_four_new_roadmap_value_funnel_venn_diagrams_and_negative_gates(self):
        new_six = ["workstream_roadmap", "chevron_flow", "funnel_flow", "venn_overlap", "as_is_to_be", "decision_ask"]
        pages = []
        for idx, bname in enumerate(new_six, 1):
            pages.append({
                "id": f"r{idx}-{bname.replace('_', '-')}", "kind": "layout",
                "blocks": [
                    {"id": f"h{idx}", "block": "slide_header",
                     "kicker": f"0{idx} 业务诊断",
                     "title": f"模块主题 {idx}",
                     "takeaway": f"核心论点总结 {idx}：以实事与数据给出明确判断",
                     "takeaway_highlight": f"论点总结 {idx}"},
                    UI_BLOCKS[bname]["example"],
                    {"id": f"f{idx}", "block": "source_footer", "text": "来源：合成演示样例。"},
                ],
            })
        doc = self._base_doc("roadmap-value-6", pages)
        budget = copy_budget(doc)
        self.assertEqual(budget["over_limit_pages"], [])
        self.assertEqual(budget["voice_flagged_pages"], [])
        self.assertEqual(budget["focus_flagged_pages"], [])
        out = self.root / "rv6_built"
        build_project(doc, out, geometry_policy="computed")
        self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
        pptx = self.root / "rv6.pptx"
        exp = ppt_runtime.export_project(out, pptx, out / "tokens.json")
        self.assertEqual(exp["status"], "pass")
        with ZipFile(pptx) as zf:
            for idx in range(1, 7):
                xml = ET.fromstring(zf.read(f"ppt/slides/slide{idx}.xml"))
                self.assertGreaterEqual(len(xml.findall(f".//{{{NS_P}}}grpSp")), 1)
                self.assertEqual(len(xml.findall(f".//{{{NS_P}}}pic")), 0)

        # Verify single-topology slide (funnel_flow, slide 3) is TOP-CENTERED (tight 16px gap below rule, footer bottom-pinned)!
        svg3 = ET.fromstring((out / "svg_output/03_r3-funnel-flow.svg").read_text(encoding="utf-8"))
        ns_svg = "{http://www.w3.org/2000/svg}"
        rule_y = next(float(el.get("y")) + float(el.get("height", "0"))
                      for el in svg3.iter(f"{ns_svg}rect") if el.get("id") == "h3--rule")
        grp_bounds = next(el.get("data-pptx-bounds")
                          for el in svg3.iter(f"{ns_svg}g") if el.get("data-pptx-object") == "group")
        _, gy, _, gh = [float(x) for x in grp_bounds.split()]
        foot_y = next(float(el.get("y"))
                      for el in svg3.iter(f"{ns_svg}text") if el.get("id") == "f3")
        top_space = gy - rule_y
        self.assertLessEqual(top_space, 22.0, f"single-topology funnel should be top-centered (top={top_space:.1f})")
        self.assertGreaterEqual(top_space, 12.0)
        self.assertGreaterEqual(foot_y, 660.0)

        # Voice lint catches leaked internal component IDs like ui.funnel_flow in visible headers
        from presentation_copy_budget import voice_flags
        leaked = voice_flags(["转化归因 / 漏斗转化图 (ui.funnel_flow)"])
        self.assertIn("coaching_narration", {f["category"] for f in leaked})

        # Negative gates: non-decreasing funnel, bad workstream span, bad venn, bad as_is_to_be, bad decision_ask
        with self.assertRaisesRegex(TemplateInputError, "non-increasing"):
            lower_ui_block({"id": "fn_bad", "block": "funnel_flow",
                            "stages": [{"label": "A", "value": 100}, {"label": "B", "value": 150}, {"label": "C", "value": 50}]})
        with self.assertRaisesRegex(TemplateInputError, "exceeds"):
            lower_ui_block({"id": "wr_bad", "block": "workstream_roadmap", "periods": ["Q1", "Q2"],
                            "workstreams": [{"name": "A", "items": [{"label": "X", "start_col": 1, "span": 2}]},
                                            {"name": "B", "items": [{"label": "Y", "start_col": 0, "span": 1}]}]})
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "vn_bad", "block": "venn_overlap",
                            "sets": [{"label": "单圈"}], "intersection": {"label": "交集"}})
        with self.assertRaisesRegex(TemplateInputError, "premises"):
            lower_ui_block({"id": "ab_bad", "block": "as_is_to_be",
                            "as_is": {"points": ["现状"]}, "to_be": {"points": ["目标"]},
                            "assumptions": {"actions": ["动作"], "premises": []}})
        with self.assertRaisesRegex(TemplateInputError, "deadline"):
            lower_ui_block({"id": "da_bad", "block": "decision_ask",
                            "decisions": [{"topic": "缺时限", "recommendation": "选B", "impact": "延期", "owner": "赞助人"}]})

    # ------------------------------------------------------------------
    # 3. Focus Review Lint Flags Unbalanced Multi-Topology & Over-Highlighting
    # ------------------------------------------------------------------
    def test_focus_review_detects_three_anti_patterns_and_writes_clean_audit_checklist(self):
        # (a) 3 topologies on one page -> too_many_topologies
        p_three = {"id": "p-three", "blocks": [
            UI_BLOCKS["composition_bar"]["example"],
            UI_BLOCKS["status_track"]["example"],
            UI_BLOCKS["interval_timeline"]["example"],
        ]}
        cats_three = {f["category"] for f in page_focus_review(p_three)["focus_flags"]}
        self.assertIn("too_many_topologies", cats_three)

        # (b) Equal 1:1 dual-topology split without focus_role -> equal_weight_split
        p_equal = {"id": "p-equal", "blocks": [
            {"id": "sp", "block": "split", "ratios": [1, 1], "items": [
                UI_BLOCKS["composition_bar"]["example"],
                UI_BLOCKS["status_track"]["example"],
            ]},
        ]}
        cats_equal = {f["category"] for f in page_focus_review(p_equal)["focus_flags"]}
        self.assertIn("equal_weight_split", cats_equal)

        # Adding asymmetric ratios or focus_role clears equal_weight_split
        p_asym = {"id": "p-asym", "blocks": [
            {"id": "sp", "block": "split", "ratios": [1, 1.9], "items": [
                UI_BLOCKS["composition_bar"]["example"],
                UI_BLOCKS["status_track"]["example"],
            ]},
        ]}
        self.assertEqual(page_focus_review(p_asym)["focus_flags"], [])

        # (c) Over-highlighted nodes (>50% and >=3 highlighted) -> over_highlighted_nodes
        p_over_hi = {"id": "p-hi", "blocks": [
            {"id": "cl", "block": "cycle_loop", "center": {"title": "核心"},
             "stages": [
                 {"title": "一", "tone": "focus"}, {"title": "二", "tone": "focus"},
                 {"title": "三", "tone": "risk"}, {"title": "四"},
             ]},
        ]}
        cats_hi = {f["category"] for f in page_focus_review(p_over_hi)["focus_flags"]}
        self.assertIn("over_highlighted_nodes", cats_hi)

        # End-to-end build emits focus_flagged_pages into audit-checklist.json without forbidden keys
        doc = self._base_doc("focus-lint-checklist", [{
            "id": "p-hi", "kind": "layout",
            "blocks": [
                {"id": "hdr", "block": "slide_header", "title": "测试全图过度高亮告警"},
                p_over_hi["blocks"][0],
            ],
        }])
        author_path = self.root / "bad-focus.json"
        author_path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        built = self.root / "bad-focus-built"
        res = _run_cli("build", "--for-audience", "--input", str(author_path),
                       "--output", str(built), "--geometry-policy", "computed", cwd=self.root)
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertEqual(out["copy_budget"]["focus_flagged_pages"], ["p-hi"])
        cl = json.loads((built / "validation/audit-checklist.json").read_text(encoding="utf-8"))
        self.assertEqual(cl["focus_flagged_pages"], ["p-hi"])
        self.assertEqual(cl["pages"][0]["copy_review"]["visual_count"], 1)
        self.assertEqual(cl["pages"][0]["copy_review"]["focus_flags"][0]["category"], "over_highlighted_nodes")

    # ------------------------------------------------------------------
    # 4. Manual Shipping, Entry Links, SKILL.md <=6KB & BD Isolation
    # ------------------------------------------------------------------
    def test_focus_manual_linked_packaged_and_bd_stays_clean(self):
        target = "references/diagram-logic-and-focus.md"
        self.assertTrue((SHARED / target).is_file())
        htr_txt = (OWN / "SKILL.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(len([ln for ln in htr_txt.splitlines() if ln.startswith("## ")]), 5)

        cases = [
            (OWN / "SKILL.md", "how-to-report", "SKILL.md"),
            (OWN / "references/ppt-storybook.md", "how-to-report", "references/ppt-storybook.md"),
            (OWN / "references/topic-index.md", "how-to-report", "references/topic-index.md"),
            (SRC / "report-audit/SKILL.md", "report-audit", "SKILL.md"),
            (SHARED / "references/ppt-data-display.md", "how-to-report", "references/ppt-data-display.md"),
        ]
        for path, skill, rel in cases:
            with self.subTest(path=str(path.relative_to(PROJECT))):
                self.assertIn(target, _links_of(path, skill, rel))

        # Shipped in how-to-report & report-audit; NOT leaked into standalone business-discovery
        pkgs = packager.expected_packages(PROJECT)
        for skill in ("how-to-report", "report-audit"):
            self.assertIn(target, pkgs[skill])
        bd = packager.expected_bd(PROJECT)
        self.assertNotIn(target, bd)


if __name__ == "__main__":
    unittest.main()
