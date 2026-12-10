"""Component-level regression tests for v0.37.1:
- P0: Single-Source-of-Truth (SSOT) consistency across registry, CLI discover, SKILL.md, docs & deferred registry
- P2-1: Universal integer-aware nice axis ticks (no 7.5/22.5 decimals on integer chart domains)
- P2-2: Dual-coded stadium capsule badge & dynamic legend for compound A/R / R/A in ui.raci_matrix
- P2-3: Content-weighted right card heights & left-zone convergence bracket in ui.organic_split_focus
- P2-4: Engine-level CJK orphan-character & mid-quote wrapping protection in text_measure.wrap_text()
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
PPT_ENGINE_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "runtime" / "ppt-engine" / "scripts"
TOOLS_DIR = PROJECT_ROOT / "tools"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS, PPT_ENGINE_SCRIPTS, TOOLS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from package_skills import verify_ssot_consistency  # noqa: E402
from presentation_chart_assets import _format_axis_tick, compute_nice_axis_ticks  # noqa: E402
from presentation_typography import source_line_ranges  # noqa: E402
from presentation_ui_blocks import lower_ui_block  # noqa: E402
from presentation_ui_v037_batch import organic_split_focus_svg  # noqa: E402
from presentation_ui_v037_blocks import raci_matrix_svg  # noqa: E402
from text_measure import measure_text, wrap_text  # noqa: E402

P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
SVG_NS = "{http://www.w3.org/2000/svg}"


class V0371SSOTAndComponentPolishTests(unittest.TestCase):
    # ------------------------------------------------------------------
    # P0: SSOT Consistency Across Code, Registry, CLI Discover & Docs
    # ------------------------------------------------------------------
    def test_01_p0_ssot_consistency_and_cli_discover_counts(self):
        verify_ssot_consistency(PROJECT_ROOT)

        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(HTR_SCRIPTS / "report_engine.py"), "discover"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        disc = json.loads(proc.stdout)
        self.assertEqual(disc["ui_blocks_count"], 75)
        self.assertEqual(disc["active_templates_count"], 25)
        self.assertEqual(disc["prototype_templates_count"], 19)
        self.assertEqual(disc["executive_templates_count"], 6)
        self.assertEqual(disc["ft_charts_count"], 68)
        self.assertEqual(disc["style_skins_count"], 24)
        self.assertEqual(disc["total_registered_assets"], 168)

        proc_tpl = subprocess.run(
            [sys.executable, "-X", "utf8", str(HTR_SCRIPTS / "report_engine.py"), "discover", "--templates"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc_tpl.returncode, 0, proc_tpl.stderr)
        tpls = json.loads(proc_tpl.stdout)
        self.assertEqual(tpls["count"], 25)
        self.assertEqual(tpls["executive_templates_count"], 6)

    # ------------------------------------------------------------------
    # P2-1: Universal Integer-Aware Nice Axis Ticks
    # ------------------------------------------------------------------
    def test_02_p2_1_integer_axis_ticks_never_emit_fractional_labels(self):
        # Exact regression cases across diverse integer domains
        t30 = compute_nice_axis_ticks(0, 30, integer=True)
        self.assertEqual(t30, [0.0, 10.0, 20.0, 30.0])
        self.assertEqual([_format_axis_tick(v) for v in t30], ["0", "10", "20", "30"])

        for lo, hi in ((0, 100), (0, 20), (0, 15), (0, 12), (0, 7), (0, 18), (-10, 20), (10, 40)):
            ticks = compute_nice_axis_ticks(lo, hi, integer=True)
            self.assertGreaterEqual(len(ticks), 3, f"too few ticks for [{lo}, {hi}]: {ticks}")
            self.assertLessEqual(len(ticks), 6, f"too many ticks for [{lo}, {hi}]: {ticks}")
            for v in ticks:
                self.assertEqual(v, round(v), f"non-integer tick {v} in [{lo}, {hi}]")
                self.assertNotIn(".", _format_axis_tick(v))

        # Non-integer decimal domain still produces clean decimal ticks
        t_dec = compute_nice_axis_ticks(0.0, 1.5, integer=False)
        self.assertEqual([round(v, 4) for v in t_dec], [0.0, 0.5, 1.0, 1.5])

        # End-to-end rendered chart.ordered-bar SVG must not contain '7.5' or '22.5'
        author = {
            "schema_version": "0.1", "project_id": "v0371-int-axis", "revision": 1,
            "brief": {"audience": "评审组", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "comparison", "padding": [50, 26, 50, 22], "gap": 12,
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "整数评分权重", "takeaway": "坐标刻度严格取整"},
                    {"id": "c1", "block": "ft_chart", "asset": "chart.ordered-bar",
                     "data": {"categories": ["维度甲", "维度乙", "维度丙", "维度丁"], "series": [{"name": "分值", "values": [30, 20, 15, 10]}], "unit": "分"},
                     "options": {"show_values": True, "chart_style": "corporate_theme"}},
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            ap = t / "a.json"
            bdir = t / "built"
            pptx = t / "out.pptx"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(HTR_SCRIPTS / "report_engine.py"), "build", "--geometry-policy", "computed",
                 "--input", str(ap), "--output", str(bdir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            svg_txt = next((bdir / "svg_output").glob("*.svg")).read_text(encoding="utf-8")
            self.assertNotIn(">7.5<", svg_txt)
            self.assertNotIn(">22.5<", svg_txt)
            self.assertIn(">10<", svg_txt)
            self.assertIn(">20<", svg_txt)
            self.assertIn(">30<", svg_txt)

    # ------------------------------------------------------------------
    # P2-2: Dual-Coded Stadium Badge & Dynamic Legend for A/R in RACI
    # ------------------------------------------------------------------
    def test_03_p2_2_raci_compound_ar_dual_badge_and_dynamic_legend(self):
        spec_with_ar = {
            "roles": ["总部", "分部", "法务"],
            "tasks": [
                {"name": "制度制定与审批", "assignments": ["A/R", "C", "I"]},
                {"name": "合规否决审查", "assignments": ["C", "I", "R/A"]},
            ],
            "table_style": "bottom_rule_white",
        }
        svg_ar, _, _ = raci_matrix_svg(spec_with_ar, {})
        root_ar = ET.fromstring(svg_ar)
        # Dual-coded stadium pills use rx="13.5" / rx="12.0" rounded rects + paired A & R circles
        stadium_pills = [el for el in root_ar.iter(f"{SVG_NS}rect") if el.get("rx") in {"13.5", "12.0", "13.0", "12.5"}]
        self.assertGreaterEqual(len(stadium_pills), 3, "Expected stadium badges for 2 cells + 1 legend item")
        self.assertIn("执行并终责", svg_ar)
        # Must never degrade to raw unbadged text "A/R" or "R/A" inside the table
        texts = ["".join(el.itertext()).strip() for el in root_ar.iter(f"{SVG_NS}text")]
        self.assertNotIn("A/R", texts)
        self.assertNotIn("R/A", texts)

        # Pure R/A/C/I matrix without A/R keeps the 4-item legend cleanly
        spec_plain = {
            "roles": ["总部", "分部"],
            "tasks": [
                {"name": "常规审核", "assignments": ["A", "R"]},
                {"name": "结果归档", "assignments": ["I", "R"]},
            ],
        }
        svg_plain, _, _ = raci_matrix_svg(spec_plain, {})
        self.assertNotIn("执行并终责", svg_plain)

    # ------------------------------------------------------------------
    # P2-3: Content-Weighted Right Card Heights & Convergence Bracket
    # ------------------------------------------------------------------
    def test_04_p2_3_organic_split_focus_weighted_heights_and_convergence(self):
        spec_3left = {
            "context_cards": [
                {"tag": "痛点一", "headline": "激励脱节", "detail": "缺量化载体"},
                {"tag": "痛点二", "headline": "整改反弹", "detail": "缺年度核验"},
                {"tag": "痛点三", "headline": "重复填报", "detail": "线下核对耗时", "focal": True, "tone": "risk"},
            ],
            "action_cards": [
                {"title": "主破局动作", "bullets": ["要点一：结果互用", "要点二：线上减负", "要点三：权责清晰"]},
                {"title": "推进底线", "detail": "轻量化起步，成熟一项固化一项"},
            ],
            "bridge_label": "系统破局",
        }
        svg3, W, H = organic_split_focus_svg(spec_3left, {})
        root3 = ET.fromstring(svg3)
        # 1. Convergence collector polyline must be emitted for 3-card multi-cause cluster
        polylines = list(root3.iter(f"{SVG_NS}polyline"))
        self.assertGreaterEqual(len(polylines), 1, "3-card left cluster should auto-enable convergence bracket")
        # 2. Primary right card (3 bullets) must be significantly taller than sparse bottom card (1 line)
        right_rects = [
            el for el in root3.iter(f"{SVG_NS}rect")
            if float(el.get("x") or 0) > W * 0.45 and float(el.get("width") or 0) > 400 and float(el.get("height") or 0) > 40
        ]
        self.assertEqual(len(right_rects), 2)
        h_primary = float(right_rects[0].get("height"))
        h_secondary = float(right_rects[1].get("height"))
        self.assertGreater(h_primary / h_secondary, 1.50, f"Primary/secondary heights should reflect content weight: {h_primary} vs {h_secondary}")

        # 3. 2-card single-bottleneck page keeps single-card focal origin (no convergence bracket)
        spec_2left = {
            "context_cards": [
                {"tag": "整体受控", "headline": "5/6 按期"},
                {"tag": "唯一瓶颈", "headline": "超额 3.2x", "focal": True, "tone": "risk"},
            ],
            "action_cards": [
                {"title": "主动作", "bullets": ["条目一", "条目二"]},
            ],
        }
        svg2, _, _ = organic_split_focus_svg(spec_2left, {})
        root2 = ET.fromstring(svg2)
        self.assertEqual(len(list(root2.iter(f"{SVG_NS}polyline"))), 0)

    # ------------------------------------------------------------------
    # P2-4: Engine-Level CJK Orphan-Character & Mid-Quote Wrap Guard
    # ------------------------------------------------------------------
    def test_05_p2_4_cjk_orphan_character_and_quote_wrap_prevention(self):
        # Exact reproduced banner sentence from Slide 11 at labelStrong (20px bold in 1156px box)
        s_banner = "贯穿三维 · 对标找差转化：支部按“三问”“三看”提交问题线索，对照标杆输出“差距清单 + 提升清单”，敢提问题、善找根因纳入年检评价"
        lines, widths, oversized = wrap_text(s_banner, size=20.0, max_width=1156.0, family="Microsoft YaHei", weight="700")
        self.assertEqual(oversized, [])
        self.assertGreaterEqual(len(lines), 2)
        # Must NOT split '提升清单' into '提升清' | '单”，...'
        self.assertFalse(lines[0].endswith("提升清"), f"Orphan split persisted: {lines}")
        self.assertFalse(lines[1].startswith("单"), f"Line 2 opened with orphan char '单': {lines}")
        self.assertTrue(all(w <= 1156.0 + 0.01 for w in widths))
        # Exact source_line_ranges mapping contract must hold
        ranges = source_line_ranges(s_banner, lines)
        self.assertEqual("".join(s_banner[a:b] for a, b in ranges), s_banner)

        # Also test exact width sweep where greedy break would slice right before '单'
        for mw in (980.0, 1020.0, 1060.0, 1100.0, 1156.0):
            ls_w, ws_w, ov_w = wrap_text(s_banner, size=20.0, max_width=mw, family="Microsoft YaHei", weight="700")
            self.assertEqual(ov_w, [])
            self.assertTrue(all(w <= mw + 0.01 for w in ws_w))
            for idx_l in range(1, len(ls_w)):
                self.assertFalse(ls_w[idx_l].startswith("单”"), f"width={mw} stranded orphan '单”': {ls_w}")
            self.assertEqual("".join(s_banner[a:b] for a, b in source_line_ranges(s_banner, ls_w)), s_banner)

        # Generic unseen Chinese sentences across multiple narrow widths: never leave 1-2 CJK orphan tail
        probes = [
            ("推动组织工作从零散填报走向常态化数据治理并形成可复制推广的工作法", 420.0),
            ("各部门须在每周五前完成指标核验并汇总形成“问题清单与整改方案”，提交评审组复核", 360.0),
            ("本阶段重点检验基础台账完整度与跨部门协同效率，确保按期实现全面线上化", 460.0),
        ]
        for sentence, mw in probes:
            ls, ws, ov = wrap_text(sentence, size=14.0, max_width=mw, family="Microsoft YaHei", weight="400")
            self.assertEqual(ov, [])
            self.assertTrue(all(w <= mw + 0.01 for w in ws), f"width exceeded {mw}: {ws}")
            if len(ls) >= 2:
                last_cjk = sum(1 for ch in ls[-1] if "\u4e00" <= ch <= "\u9fff")
                self.assertGreaterEqual(last_cjk, 3, f"Tiny CJK orphan tail on {sentence!r} at {mw}px -> {ls}")
            # Exact character preservation
            rgs = source_line_ranges(sentence, ls)
            self.assertEqual("".join(sentence[a:b] for a, b in rgs), sentence)


if __name__ == "__main__":
    unittest.main()
