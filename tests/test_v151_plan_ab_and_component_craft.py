"""Regression tests for HTR v1.5.1 Plan A Built-in Component Craft, Engine/Schema Bug Fixes,
and Plan B Explicit SVG Drafting Governance.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import presentation_ui_blocks as pub  # noqa: E402
import presentation_ui_diagrams as pud  # noqa: E402
import presentation_ui_topologies as put  # noqa: E402
import presentation_ui_topologies_ext as pute  # noqa: E402
import presentation_zero_path as pzp  # noqa: E402
from presentation_library import load_template, profile_path  # noqa: E402
from presentation_layout import lower_layout_page  # noqa: E402
from report_ppt import DEFAULT_TEMPLATE  # noqa: E402


def _tokens():
    _, _, vals = load_template(DEFAULT_TEMPLATE, profile_path("report-14pt"))
    return vals


class V151PlanABAndComponentCraftTests(unittest.TestCase):
    def test_01_section_band_entries_honors_columns_two_by_two_grid(self):
        toks = _tokens()
        node = pub.lower_ui_block(
            {
                "id": "band6",
                "block": "section_band",
                "title": "四项预期改善成效",
                "columns": 2,
                "entries": [
                    {"label": "表库统一", "text": "标准空白表一处统管"},
                    {"label": "换届交接", "text": "流程与清单可查"},
                    {"label": "制度同步", "text": "指南修订一次入库"},
                    {"label": "答疑有据", "text": "回答直引条文出处"},
                ],
            },
            toks,
        )
        # Verify inner grid uses 2 columns [1, 1] instead of hardcoded 4 columns [1, 1, 1, 1]
        band_col = node["children"][1]
        grid = band_col["children"][0]
        self.assertEqual(grid["type"], "grid")
        self.assertEqual(grid["columns"], [{"fr": 1.0}, {"fr": 1.0}])
        # Entry 0 and Entry 2 (row starts) must NOT have left vertical rail divider; Entry 1 & 3 DO
        kids = grid["children"]
        self.assertNotIn("surface", kids[0])
        self.assertIn("surface", kids[1])
        self.assertNotIn("surface", kids[2])
        self.assertIn("surface", kids[3])

    def test_02_chevron_flow_content_driven_height_and_compact_flag(self):
        colors = pud.diagram_colors(card_radius=0)
        spec_1line = {
            "canvas_width": 1180,
            "stages": [
                {"title": "维护台账", "items": ["共用一份台账"]},
                {"title": "一处更新", "items": ["内网实时生效"], "tone": "focus"},
                {"title": "同步三端", "items": ["看板明细简报"]},
            ],
        }
        _, _, h_1line = put.chevron_flow_svg(dict(spec_1line), colors)
        _, _, h_compact = put.chevron_flow_svg({**spec_1line, "compact": True}, colors)
        # Previously hardcoded 160px card floor made 1-line chevron ~269px tall! Now tight & content-driven.
        self.assertLess(h_1line, 185.0)
        self.assertLess(h_compact, h_1line)
        self.assertLess(h_compact, 155.0)

        # Multi-line stages still expand cleanly without clipping
        spec_3line = {
            "canvas_width": 1180,
            "stages": [
                {"title": "阶段一", "items": ["第一条明细动作", "第二条明细动作", "第三条明细动作"], "metric": "时效 ≤ 2h"},
                {"title": "阶段二", "items": ["核查要点一", "核查要点二", "核查要点三"], "metric": "准确率 ≥ 98%"},
            ],
        }
        _, _, h_3line = put.chevron_flow_svg(spec_3line, colors)
        self.assertGreater(h_3line, h_1line + 60.0)

    def test_03_input_platform_output_odd_module_balanced_and_compact(self):
        toks = _tokens()
        spec = {
            "id": "ipo3",
            "block": "input_platform_output",
            "inputs": {"title": "输入", "items": ["规则", "台账"]},
            "platform": {"title": "飞书数字员工", "subtitle": "核心能力", "modules": ["党务辅助技能", "办公提效技能", "党建业务知识库"]},
            "outputs": {"title": "产出", "items": ["清单", "提醒"]},
        }
        n_def = pub.lower_ui_block(dict(spec), toks)
        center_col = n_def["children"][1]
        # With 3 modules: first 2 go into 2-col grid (`ipo3--pmods`), 3rd spans full width below (`ipo3--pm3`)!
        child_ids = [c["id"] for c in center_col["children"]]
        self.assertIn("ipo3--pmods", child_ids)
        self.assertIn("ipo3--pm3", child_ids)
        grid_node = next(c for c in center_col["children"] if c["id"] == "ipo3--pmods")
        self.assertEqual(len(grid_node["children"]), 2)
        self.assertEqual(grid_node["columns"], [{"fr": 1.0}, {"fr": 1.0}])

        # Compact flag reduces vertical padding/gaps
        n_cmp = pub.lower_ui_block({**spec, "compact": True}, toks)
        self.assertLess(n_cmp["children"][1]["padding"][1], n_def["children"][1]["padding"][1])

    def test_04_paired_evidence_card_context_top_and_step_sequence_compact(self):
        toks = _tokens()
        node = pub.lower_ui_block(
            {
                "id": "pec1",
                "block": "paired_evidence_card",
                "orientation": "context_top",
                "columns": 2,
                "items": [
                    {"path": "a.png", "badge": "端一", "title": "网页看板", "detail": "总进度一屏看全"},
                    {"path": "b.png", "badge": "端二", "title": "明细视图", "detail": "逐支部逐节点对账"},
                ],
            },
            toks,
        )
        first_pair = node["children"][0]
        # Context card strictly precedes image box (Context-Before-Image!)
        self.assertEqual(first_pair["children"][0]["id"], "pec1--p0-cap")
        self.assertEqual(first_pair["children"][1]["id"], "pec1--p0-imgbox")
        self.assertGreaterEqual(first_pair["children"][1]["children"][0]["height"], 180.0)

        # Alias 'top_caption' also maps to context_top
        node_alias = pub.lower_ui_block(
            {
                "id": "pec2",
                "block": "paired_evidence_card",
                "orientation": "top_caption",
                "compact": True,
                "items": [{"path": "a.png", "title": "看板"}],
            },
            toks,
        )
        self.assertEqual(node_alias["children"][0]["id"], "pec2--p0-cap")
        self.assertLessEqual(node_alias["children"][1]["children"][0]["height"], 155.0)

        # step_sequence compact reduces height
        ss_spec = {
            "canvas_width": 1180,
            "steps": [
                {"title": "写规程", "icon": "book", "items": ["把经验写成步骤"]},
                {"title": "试跑调准", "icon": "server", "items": ["样本实测纠偏"], "tone": "focus"},
                {"title": "注入上岗", "icon": "check", "items": ["固化复用技能"]},
            ],
        }
        _, _, h_ss = pute.step_sequence_svg(dict(ss_spec), toks)
        _, _, h_ss_cmp = pute.step_sequence_svg({**ss_spec, "compact": True}, toks)
        self.assertLess(h_ss_cmp, h_ss)

    def test_05_cycle_loop_tight_cards_and_compact_knob(self):
        colors = pud.diagram_colors(card_radius=0)
        spec = {
            "canvas_width": 1180,
            "center": {"title": "数字员工培养", "subtitle": "循环联动"},
            "stages": [
                {"badge": "01", "title": "问题文化", "detail": "从填报中发现堵点"},
                {"badge": "02", "title": "对标文化", "detail": "对标兄弟企业找差距"},
                {"badge": "03", "title": "奋斗文化", "tone": "focus", "detail": "围绕难点集中攻关"},
                {"badge": "04", "title": "战功文化", "detail": "做法沉淀为技能规范"},
            ],
        }
        svg_def, w, h_def = put.cycle_loop_svg(dict(spec), colors)
        svg_cmp, _, h_cmp = put.cycle_loop_svg({**spec, "compact": True}, colors)
        self.assertLess(h_cmp, h_def)
        root = ET.fromstring(svg_def)
        # Cards should be pulled comfortably inward from x=0 (not stranded at far edges with 260px desert!)
        sc_rects = [el for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "rect" and "-sc" in (el.get("id") or "") and "-scb" not in (el.get("id") or "")]
        self.assertEqual(len(sc_rects), 4)
        left_xs = [float(r.get("x")) for r in sc_rects if float(r.get("x")) < w / 2]
        self.assertTrue(all(x > 20.0 for x in left_xs), f"Expected left callout cards inset toward ring, got {left_xs}")
        # Check governance passes cleanly
        gov = pzp.inspect_svg_governance(svg_cmp, slot_width=1180, slot_height=340, card_radius=0)
        self.assertTrue(gov["valid"], gov)

    def test_06_check_svg_blocks_body_gradients_unless_allowed(self):
        grad_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 120">'
            '<defs><linearGradient id="g"><stop offset="0" stop-color="#0077C8"/><stop offset="1" stop-color="#CB333B"/></linearGradient></defs>'
            '<rect x="20" y="20" width="1140" height="80" fill="url(#g)"/>'
            '<text x="590" y="66" font-size="20" text-anchor="middle" fill="#FFFFFF">双刃剑</text>'
            '</svg>'
        )
        rep_block = pzp.inspect_svg_governance(grad_svg, slot_width=1180, slot_height=120)
        self.assertFalse(rep_block["valid"])
        self.assertTrue(rep_block["gradient_blocked"])
        self.assertEqual(rep_block["gradient_count"], 1)
        self.assertTrue(any("DOC_BODY_GRADIENT_FORBIDDEN" in h for h in rep_block["fix_hints"]))

        rep_allow = pzp.inspect_svg_governance(grad_svg, slot_width=1180, slot_height=120, allow_gradient=True)
        self.assertTrue(rep_allow["valid"], rep_allow)
        self.assertFalse(rep_allow["gradient_blocked"])

    def test_07_measure_catches_duplicate_ids_and_gives_actionable_recovery_hint(self):
        engine = PROJECT / "skills" / "how-to-report" / "scripts" / "report_engine.py"
        doc = {
            "schema_version": "0.1",
            "project_id": "v151-measure-test",
            "revision": 1,
            "brief": {"language": "zh-CN", "audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h", "block": "slide_header", "title": "第一页标题"},
                        {
                            "id": "ipo1", "block": "input_platform_output",
                            "inputs": {"title": "输入", "items": ["甲" * 24, "乙" * 24, "丙" * 24, "丁" * 24]},
                            "platform": {"title": "平台", "modules": ["模块一", "模块二", "模块三", "模块四", "模块五", "模块六"]},
                            "outputs": {"title": "产出", "items": ["一" * 24, "二" * 24, "三" * 24, "四" * 24]},
                        },
                        {
                            "id": "c1", "block": "structured_list_card", "title": "冗余卡",
                            "items": [{"lead": f"条{i}", "detail": "详细说明文案占位" * 4} for i in range(1, 7)],
                        },
                    ],
                },
                {
                    "id": "p2", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h", "block": "slide_header", "title": "第二页标题"},
                        {"id": "c2", "block": "callout_banner", "text": "内容二"},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v151-dup-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-B", str(engine), "measure", "--compact", "--input", str(ap)],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            raw_json = (proc.stdout or proc.stderr).strip()
            payload = json.loads(raw_json[raw_json.find("{"):])
            self.assertFalse(payload["valid"], payload)
            errs = payload.get("errors_summary") or []
            codes = [e.get("code") for e in errs]
            self.assertIn("duplicate_object_id", codes, payload)
            ov_errs = [e for e in errs if e.get("code") == "layout_overflow"]
            self.assertTrue(ov_errs, payload)
            self.assertIn("compact", ov_errs[0].get("recovery_hint", ""), ov_errs[0])

    def test_08_plan_a_plan_b_codified_in_skill_and_line_budget_clean(self):
        gram = (PROJECT / "skill-src" / "shared" / "references" / "diagram-generative-grammar.md").read_text(encoding="utf-8")
        htr = (PROJECT / "skill-src" / "how-to-report" / "SKILL.md").read_text(encoding="utf-8")
        for tok in ("Plan A", "Plan B", "DOC_BODY_GRADIENT_FORBIDDEN", "context_top", "columns: 2"):
            self.assertIn(tok, gram)
        self.assertIn("Plan A", htr)
        self.assertIn("Plan B", htr)
        self.assertLess(max(len(ln) for ln in htr.splitlines()), 700)


if __name__ == "__main__":
    unittest.main()
