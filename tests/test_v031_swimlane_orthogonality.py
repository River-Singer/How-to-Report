"""v0.31 regression tests: orthogonal 2-level swimlane (Entity | Dept x Stage) + decoupled
system_strip carrier bar, PowerPoint CJK width headroom guidance, and report-audit P1 checks."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT / "skills" / "how-to-report" / "scripts"
HTR_ENGINE = HTR_SCRIPTS / "report_engine.py"
HTR_PKG = PROJECT / "skills" / "how-to-report"
AUDIT_PKG = PROJECT / "skills" / "report-audit"
BD_PKG = PROJECT / "business-discovery"


def _run(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(script), *args],
        cwd=str(cwd or PROJECT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class V031SwimlaneOrthogonalityTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="htr-v031-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_grouped_two_level_swimlane_and_system_strip_build_cleanly(self):
        if str(HTR_SCRIPTS) not in sys.path:
            sys.path.insert(0, str(HTR_SCRIPTS))
        from pptx_facts import inspect_pptx_facts
        from presentation_ui_topologies import swimlane_flow_svg

        colors = {
            "ink": "#1F2933", "dark": "#333F48", "muted": "#505050",
            "accent": "#0077C8", "risk": "#CB333B", "risk_soft": "#FDF2F2",
            "white": "#FFFFFF", "surface": "#F8FAFC", "rule": "#CBD5E1",
        }
        spec = {
            "group_header": "主体",
            "lane_header": "部门/角色",
            "stages": ["① 提案分解", "② 方案编制", "③ 评估评审", "④ 汇合决断", "⑤ 实施投产", "⑥ 绩效确认"],
            "lanes": [
                {"id": "ext", "group": "外部方", "group_sub": "合作方", "label": "VCTC / SAIC"},
                {"id": "ce", "group": "SVW", "group_sub": "上汽大众", "label": "CE / 研发"},
                {"id": "dept", "group": "SVW", "group_sub": "上汽大众", "label": "专业部门", "tone": "focus"},
                {"id": "fmk", "group": "SVW", "group_sub": "上汽大众", "label": "管理层/财务"},
                {"id": "aitc", "group": "AITC", "group_sub": "独立主体", "group_tone": "focus", "label": "AITC 研发", "tone": "focus"},
            ],
            "nodes": [
                {"id": "n1", "lane": "ext", "stage": 0, "label": "外方提方案"},
                {"id": "n2", "lane": "ce", "stage": 0, "label": "01 任务分解"},
                {"id": "n3", "lane": "ce", "stage": 1, "label": "02-03 H0→H1"},
                {"id": "n4", "lane": "dept", "stage": 2, "label": "04 评估表态", "tone": "focus"},
                {"id": "n5", "lane": "fmk", "stage": 2, "label": "06 内部评审会"},
                {"id": "n6", "lane": "fmk", "stage": 3, "label": "汇合决断(H3/H6)"},
                {"id": "n7", "lane": "dept", "stage": 4, "label": "07 VAVE 实施"},
                {"id": "n8", "lane": "fmk", "stage": 5, "label": "08 确认节约值"},
                {"id": "n9", "lane": "aitc", "stage": 0, "label": "AITC 接入主链", "tone": "focus"},
            ],
            "edges": [
                {"from": "n1", "to": "n2"},
                {"from": "n2", "to": "n3"},
                {"from": "n3", "to": "n4"},
                {"from": "n9", "to": "n4", "tone": "focus"},
                {"from": "n4", "to": "n5"},
                {"from": "n5", "to": "n6"},
                {"from": "n6", "to": "n7"},
                {"from": "n7", "to": "n8"},
            ],
            "system_strip": {
                "title": "承载系统 / 工具",
                "subtitle": "IT 载体（非组织）",
                "items": [
                    {"title": "既有 PKO 系统不变", "detail": "不动底层审批 · 数据隔离"},
                    {"title": "飞书 → MASTer", "detail": "采集→复核→结构化纪要", "tone": "focus"},
                    {"title": "集团目标接口", "detail": "Regional PKO↔API↔飞书"},
                ],
            },
        }
        markup, _, _ = swimlane_flow_svg(spec, colors)
        # 3 merged Level-1 Entity group cells (外部方 / SVW spanning 3 rows / AITC)
        self.assertEqual(markup.count('id="sw-gc'), 3)
        self.assertIn(">主体<", markup)
        self.assertIn(">部门/角色<", markup)
        self.assertIn(">承载系统 / 工具<", markup)
        self.assertEqual(markup.count('id="sw-scard'), 3)

        # End-to-end build via report_engine.py
        author = {
            "schema_version": "0.1",
            "project_id": "v031-orthogonal-swimlane-test",
            "revision": 1,
            "brief": {
                "audience": "项目管理层",
                "decision_goal": "对齐跨主体流程演进",
                "palette_id": "classic",
            },
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1",
                    "kind": "layout",
                    "intent": "process",
                    "job": "用严格正交的两级泳道与独立系统载体栏呈现跨主体协作",
                    "notes": "本页按主体与部门两级正交展示跨主体协作主链，并在底栏单列系统载体。",
                    "blocks": [
                        {
                            "id": "h1",
                            "block": "slide_header",
                            "kicker": "跨主体流程",
                            "title": "目标统一泳道",
                            "takeaway": "内部审批主链不变，叠加飞书纪要与 AITC 接入协同",
                        },
                        {"id": "sw1", "block": "swimlane_flow", **spec},
                        {"id": "f1", "block": "source_footer", "text": "来源：测试样例。"},
                    ],
                }
            ],
        }

        def build(doc, stem, *, for_audience):
            path = self.root / f"{stem}.json"
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
            pptx = self.root / f"{stem}.pptx"
            result = _run(
                HTR_ENGINE, "build", *(["--for-audience"] if for_audience else []),
                "--input", str(path), "--output", str(self.root / stem), "--pptx", str(pptx),
            )
            return result, pptx

        # Keep the full technical specimen. It cannot be published to an audience.
        rejected, missing = build(author, "rejected", for_audience=True)
        self.assertNotEqual(rejected.returncode, 0)
        error = json.loads(rejected.stderr or rejected.stdout)["error"]
        self.assertIn("copy_over_200", error)
        self.assertIn("271", error)
        self.assertFalse(missing.exists())
        self.assertFalse(Path(f"{missing}.final-binding.json").exists())

        def verify_native(doc, stem, *, for_audience, expected_chars):
            res, pptx = build(doc, stem, for_audience=for_audience)
            self.assertEqual(res.returncode, 0, res.stderr + "\n" + res.stdout)
            self.assertTrue(pptx.is_file())
            payload = json.loads(res.stdout)
            self.assertEqual(payload["check_status"], "pass")
            self.assertEqual(payload["audience_gate"]["enforced"], for_audience)
            for key in ("orthogonality_flagged_pages", "ellipsis_truncation_pages", "voice_flagged_pages"):
                self.assertEqual(payload["copy_budget"][key], [], key)
            facts = inspect_pptx_facts(pptx)
            page, = facts["pages"]
            self.assertEqual(page["rendered_pptx_chars"], expected_chars)
            expected = [] if for_audience else ["copy_over_200"]
            self.assertEqual([b["category"] for b in facts["blockers"]], expected)
            # Count entity groups, lanes, stages, nodes, arrows and system cards in the actual slide.
            with ZipFile(pptx) as package:
                slide = ET.fromstring(package.read("ppt/slides/slide1.xml"))
            names = [x.get("name", "") for x in slide.findall(".//{*}cNvPr")]
            for tag, count in {"gc": 3, "lb": 5, "sh": 6, "nd": 9, "ah": 8, "scard": 3}.items():
                self.assertEqual(sum(1 for n in names if re.search(rf"-{tag}\d+", n)), count, tag)

        verify_native(author, "engineering", for_audience=False, expected_chars=271)

        # Remove labels repeated in group and stage headers. Keep all roles, steps and edges.
        concise: dict = deepcopy(author)
        header, diagram, _ = concise["pages"][0]["blocks"]
        header.pop("kicker")
        header.update(title="跨主体协作", takeaway="审批不变，接入飞书和 AITC")
        diagram["lanes"][4]["label"] = "研发"  # Already grouped under AITC.
        diagram["stages"] = ["提案", "编制", "评审", "决断", "投产", "绩效"]
        labels = [
            "提案", "01 分解", "02-03 H0→H1", "04 评估表态", "06 内部评审",
            "H3/H6", "07 VAVE 实施", "08 确认节约值", "接入主链",
        ]
        for node, label in zip(diagram["nodes"], labels, strict=True):
            node["label"] = label
        strip = diagram["system_strip"]
        strip.update(title="IT 系统", subtitle="工具")
        strip["items"][0].update(title="PKO 不变", detail="原审批·数据隔离")
        verify_native(concise, "audience", for_audience=True, expected_chars=200)

    def test_flat_swimlane_remains_backward_compatible(self):
        if str(HTR_SCRIPTS) not in sys.path:
            sys.path.insert(0, str(HTR_SCRIPTS))
        from presentation_ui_topologies import swimlane_flow_svg

        colors = {
            "ink": "#1F2933", "dark": "#333F48", "muted": "#505050",
            "accent": "#0077C8", "risk": "#CB333B", "risk_soft": "#FDF2F2",
            "white": "#FFFFFF", "surface": "#F8FAFC", "rule": "#CBD5E1",
        }
        spec = {
            "stages": ["阶段一", "阶段二"],
            "lanes": [{"id": "a", "label": "业务部"}, {"id": "b", "label": "IT 部"}],
            "nodes": [
                {"id": "n1", "lane": "a", "stage": 0, "label": "提需求"},
                {"id": "n2", "lane": "b", "stage": 1, "label": "交付上线"},
            ],
            "edges": [{"from": "n1", "to": "n2"}],
        }
        markup, _, _ = swimlane_flow_svg(spec, colors)
        self.assertEqual(markup.count('id="sw-gc'), 0)
        self.assertEqual(markup.count('id="sw-scard'), 0)

    def test_skill_catalog_and_synced_packages_encode_orthogonality_rules(self):
        # Catalog exposes new fields & rules
        res = _run(HTR_ENGINE, "ui-blocks", "swimlane_flow")
        self.assertEqual(res.returncode, 0, res.stderr)
        meta = json.loads(res.stdout)
        for field in ("group_header", "lane_header", "system_strip"):
            self.assertIn(field, meta["optional_fields"])
        self.assertIn("正交", meta["logic_relation"])

        # All 3 packaged skills synced + structured SKILL.md intact
        htr_pkg_txt = (HTR_PKG / "SKILL.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(len([ln for ln in htr_pkg_txt.splitlines() if ln.startswith("## ")]), 5)
        for ref in (
            HTR_PKG / "references" / "report-standard.md",
            AUDIT_PKG / "references" / "report-standard.md",
            BD_PKG / "references" / "report-standard.md",
        ):
            txt = ref.read_text(encoding="utf-8")
            self.assertIn("纵横正交", txt, str(ref))
            self.assertIn("system_strip", txt, str(ref))
            self.assertIn("PowerPoint", txt, str(ref))
        for ref in (
            HTR_PKG / "references" / "diagram-logic-and-focus.md",
            AUDIT_PKG / "references" / "diagram-logic-and-focus.md",
        ):
            txt = ref.read_text(encoding="utf-8")
            self.assertIn("二维泳道与矩阵正交分类铁律", txt, str(ref))
            self.assertIn("PowerPoint 中文渲染横向安全余量", txt, str(ref))
        for ref in (
            HTR_PKG / "references" / "ppt-visual-review.md",
            AUDIT_PKG / "references" / "ppt-visual-review.md",
        ):
            txt = ref.read_text(encoding="utf-8")
            self.assertIn("二维泳道图与矩阵正交分类核查", txt, str(ref))
        audit_skill = (AUDIT_PKG / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("二维泳道/矩阵正交分类纯度", audit_skill)

    def test_connectivity_prefix_dedup_cover_notes_and_honest_audit_gates(self):
        if str(HTR_SCRIPTS) not in sys.path:
            sys.path.insert(0, str(HTR_SCRIPTS))
        audit_scripts = AUDIT_PKG / "scripts"
        if str(audit_scripts) not in sys.path:
            sys.path.insert(0, str(audit_scripts))
        from presentation_ui_topologies import (
            as_is_to_be_svg,
            decision_ask_svg,
            process_flow_svg,
            swimlane_flow_svg,
        )
        from presentation_storyline_bridge import compile_storyline_to_author, storyline_template
        from presentation_copy_budget import voice_flags
        from report_ppt import TemplateInputError
        import audit_checklist as ac

        colors = {
            "ink": "#1F2933", "dark": "#333F48", "muted": "#505050",
            "accent": "#0077C8", "risk": "#CB333B", "risk_soft": "#FDF2F2",
            "white": "#FFFFFF", "surface": "#F8FAFC", "rule": "#CBD5E1",
        }

        # 1. process_flow catches disconnected end node (missing n2 -> n3 link)
        with self.assertRaisesRegex(TemplateInputError, "disconnected orphan|no incoming edge"):
            process_flow_svg(
                {
                    "nodes": [
                        {"id": "n1", "kind": "start", "label": "开始"},
                        {"id": "n2", "kind": "step", "label": "处理"},
                        {"id": "n3", "kind": "end", "label": "收尾"},
                    ],
                    "edges": [{"from": "n1", "to": "n2"}],
                },
                colors,
            )

        # 2. swimlane_flow with edges catches disconnected orphan node (dead island)
        with self.assertRaisesRegex(TemplateInputError, "disconnected orphan"):
            swimlane_flow_svg(
                {
                    "stages": ["S1", "S2", "S3"],
                    "lanes": [{"id": "a", "label": "A部门"}, {"id": "b", "label": "B部门"}],
                    "nodes": [
                        {"id": "x1", "lane": "a", "stage": 0, "label": "发起"},
                        {"id": "x2", "lane": "b", "stage": 1, "label": "评估"},
                        {"id": "orphan", "lane": "a", "stage": 1, "label": "孤岛节点"},
                        {"id": "x3", "lane": "a", "stage": 2, "label": "归档"},
                    ],
                    "edges": [{"from": "x1", "to": "x2"}, {"from": "x2", "to": "x3"}],
                },
                colors,
            )

        # 3. Prefix dedup + non-quantitative default label in as_is_to_be & decision_ask
        ab_svg, _, _ = as_is_to_be_svg(
            {
                "as_is": {"title": "现状", "points": ["纯 Excel 记录"]},
                "assumptions": {"actions": ["接入主链"], "premises": ["不动旧系统"]},
                "to_be": {"title": "目标", "points": ["统一沉淀"]},
                "rebuttal": {"concern": "反方质疑：为何不重做？", "response": "事实拆驳与兜底：旧系统稳定。"},
            },
            colors,
        )
        self.assertIn(">前提假设与边界<", ab_svg)
        self.assertNotIn("测算边界", ab_svg)
        self.assertNotIn("反方质疑：反方质疑：", ab_svg)
        self.assertNotIn("事实拆驳与兜底：事实拆驳与兜底：", ab_svg)

        da_svg, _, _ = decision_ask_svg(
            {
                "decisions": [
                    {
                        "topic": "AITC 决策口径",
                        "recommendation": "建议 A：对齐双线并行",
                        "impact": "模板无法定义",
                        "owner": "管理层",
                        "deadline": "开发前",
                    }
                ],
                "supports": [
                    {
                        "blocker": "阻塞：纪要散落邮件",
                        "ask": "需协助：授权模板设计",
                        "owner": "项目组",
                        "deadline": "确认后",
                    }
                ],
            },
            colors,
        )
        self.assertNotIn("建议：建议", da_svg)
        self.assertNotIn("阻塞：阻塞", da_svg)
        self.assertNotIn("需协助：需协助", da_svg)

        # 4. Storyline cover hero hierarchy + zero draft placeholder leak + voice_flags catches placeholder
        sl = storyline_template("v031-cover-test")
        author, _ = compile_storyline_to_author(sl)
        cov_content = author["pages"][0]["blocks"][0]["content"]
        self.assertEqual(cov_content.get("hero_title") or cov_content.get("subtitle"), "专项议题推进与决策汇报")
        self.assertEqual(cov_content.get("eyebrow") or cov_content.get("title"), "核心议题决策汇报")
        self.assertNotIn("请据实补充", author["pages"][0]["notes"])
        pflags = voice_flags(["本页聚焦主题，请据实补充核心事实与依据。"])
        self.assertTrue(any(f["category"] == "draft_placeholder" for f in pflags))

        # 5. Audit honesty gate: blocks self-contradiction & boilerplate A8; caps constrained_host_self_check at conditional
        cl = {
            "schema": ac.CHECKLIST_SCHEMA,
            "project_id": "honesty-test",
            "revision": 1,
            "input_sha256": "a" * 64,
            "receipt_sha256": "b" * 64,
            "pptx_sha256": None,
            "page_count": 4,
            "pages": [{"page_index": i, "page_id": f"p{i}", "job": "j", "requires_a8_translation_check": True} for i in range(1, 5)],
            "objectives": [{"id": oid, "focus": desc, "required": True} for oid, desc in ac.CORE_OBJECTIVES]
            + [{"id": ac.A8_ID, "focus": ac.A8_DESC, "required": True, "triggered_pages": ["p1", "p2", "p3", "p4"]}],
            "a8_triggered_pages": ["p1", "p2", "p3", "p4"],
            "author_policy": "test",
        }
        cl_sha = ac.canonical_sha256(cl)

        def _base_res(ctx="isolated_clean", method="独立盲审全部 PNG", boilerplate=False):
            return {
                "schema": ac.RESULTS_SCHEMA,
                "project_id": "honesty-test",
                "revision": 1,
                "checklist_sha256": cl_sha,
                "input_sha256": "a" * 64,
                "auditor": {
                    "context": ctx,
                    "blind_first_read": ctx == "isolated_clean",
                    "method": method,
                    "viewed_png_pages": ["p1", "p2", "p3", "p4"],
                },
                "pages_covered": ["p1", "p2", "p3", "p4"],
                "objectives": {
                    oid: {"status": "pass", "findings": []} for oid, _ in ac.CORE_OBJECTIVES
                } | {
                    ac.A8_ID: {
                        "status": "pass",
                        "findings": [],
                        "page_checks": [
                            {
                                "page_id": f"p{i}",
                                "preserved": (
                                    ["页面标题、导语与来源行全文", "正文文字与原版逐字一致且图示结构完全对应"]
                                    if boilerplate else [f"第 {i} 页特有业务事实与约束口径"]
                                ),
                                "simplified": [],
                                "omitted": [],
                                "critical_distortion": False,
                            }
                            for i in range(1, 5)
                        ],
                    }
                },
                "gate_status": "pass" if ctx == "isolated_clean" else "conditional",
            }

        # Contradiction: claims isolated_clean while method admits same-context self-audit
        with self.assertRaisesRegex(ac.AuditValidationError, "same-context self-audit"):
            ac.verify_audit_results(cl, _base_res("isolated_clean", "独立性限制：审计在复刻同一上下文内完成，非物理隔离会话"))

        # Boilerplate copy-paste A8 across all 4 pages
        with self.assertRaisesRegex(ac.AuditValidationError, "boilerplate"):
            ac.verify_audit_results(cl, _base_res("isolated_clean", "clean isolated subagent", boilerplate=True))

        # Honest constrained_host_self_check accepted and capped at conditional
        out = ac.verify_audit_results(cl, _base_res("constrained_host_self_check", "本宿主无子代理隔离，执行同会话自检"))
        self.assertTrue(out["valid"])
        self.assertFalse(out["independent_audit_verified"])
        self.assertEqual(out["gate_status"], "conditional")


if __name__ == "__main__":
    unittest.main()
