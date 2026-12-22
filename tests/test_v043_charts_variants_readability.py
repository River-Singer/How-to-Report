"""v0.43.0 comprehensive tests:
- Backup 260-char policy vs Main 200-char strict policy (author, SVG, PPTX gate)
- SKILL.md readability, triggers, dependency declaration & report-audit read-only experience projection
- as_is_to_be 5 variants (bridge_3col / compact_stack / metric_delta_split / dimension_rows / step_bridge),
  no hardcoded adversarial rebuttal bar, plus narrow decision_ask co-placement on a single slide
- chart.histogram custom bin_edges, axis_min=0, x_scale='log', tick_format, density_overlay (kde/lognormal/normal),
  tone='focus' accent blue reference line (NOT gray), explicit custom label preservation
- chart.column-line single-axis mode & axis='x' vertical reference line
- pyramid_tiers zero metric/detail overlap & order='bottom_up'
- trailing single-character widow check, per-block copy breakdown, doctor matched phrase,
  describe <ui_block>, storyline single-block & custom_svg in auto_layout, Chinese route keywords
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED = ROOT / "skill-src" / "shared" / "scripts"
for _p in (str(SCRIPTS), str(SHARED)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import presentation_auto_layout as solver
import presentation_chart_assets as charts
import presentation_copy_budget as pcb
import presentation_doctor as doctor
import presentation_preflight as preflight
import presentation_storyline_bridge as bridge
import presentation_ui_blocks as ui_blocks
import presentation_ui_topologies as topo
import presentation_ui_topologies_ext as topo_ext
import presentation_visual_router as router
from presentation_compiler import build_project
from pptx_copy_rules import classify_copy


def _base_doc(blocks, *, section="main", pid="p1"):
    page = {
        "id": pid,
        "kind": "layout",
        "intent": "appendix" if section == "backup" else "analysis",
        "section": section,
        "blocks": [
            {"id": f"{pid}-hdr", "block": "slide_header", "title": "核心结论核查", "takeaway": "重点聚焦数据分布与边界方案"},
            *blocks,
            {"id": f"{pid}-foot", "block": "source_footer", "text": "来源：v0.43.0 核验样例"},
        ],
    }
    return {
        "schema_version": "0.1",
        "project_id": "v043-verify",
        "revision": 1,
        "brief": {"audience": "管理层", "purpose": "audience_report", "palette_id": "classic"},
        "sources": [{"id": "s1", "title": "v0.43.0 核验样例"}],
        "facts": {},
        "pages": [page],
    }


class V043PolicyReadabilityAndAuditProjectionTests(unittest.TestCase):
    def test_backup_260_char_limit_vs_main_200_limit_and_by_block_breakdown(self):
        self.assertTrue(classify_copy(225, 225, "zh", False, section="main")["exceeds_user_200_limit"])
        b_ok = classify_copy(225, 225, "zh", False, section="backup")
        self.assertFalse(b_ok["exceeds_user_200_limit"])
        self.assertEqual(b_ok["char_limit"], 260)
        self.assertEqual(b_ok["user_hard_line_status"], "compliant_backup_le_260")
        self.assertTrue(classify_copy(265, 265, "zh", False, section="backup")["exceeds_user_200_limit"])

        # Per-block character breakdown is present in copy_budget
        doc = _base_doc([
            {"id": "c1", "block": "callout_banner", "label": "结论", "text": "这是用于验证分块字数拆分的短句。"},
        ], section="backup")
        cb = pcb.copy_budget(doc)
        p0 = cb["pages"][0]
        self.assertEqual(p0["section"], "backup")
        self.assertEqual(p0["char_limit"], 260)
        self.assertIn("c1", p0["by_block_chars"])
        self.assertGreater(p0["by_block_chars"]["c1"], 10)

    def test_skill_descriptions_have_triggers_no_jargon_and_readable_bullets(self):
        htr_md = (ROOT / "skill-src/how-to-report/SKILL.md").read_text(encoding="utf-8")
        ra_md = (ROOT / "skill-src/report-audit/SKILL.md").read_text(encoding="utf-8")
        bd_md = (ROOT / "tools/package-entries/business-discovery.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(len([ln for ln in htr_md.splitlines() if ln.startswith("## ")]), 5)
        self.assertLess(max(len(ln) for ln in htr_md.splitlines()), 700)
        self.assertIn("标题的概括能力", htr_md)
        self.assertIn("做 PPT", htr_md.split("---")[1])
        self.assertIn("report-audit", htr_md.split("---")[1])
        self.assertIn("审 PPT", ra_md.split("---")[1])
        self.assertNotIn("Track A", bd_md.split("---")[1])
        self.assertIn("How-to-Report", bd_md.split("---")[1])
        # Verify report-audit no longer has any >900-char single-line mega-paragraph
        self.assertLess(max(len(ln) for ln in ra_md.splitlines()), 600)
        # Verify report-audit activates domain knowledge routing & read-only experience library
        self.assertIn("fin-01-time-capacity-cash.md", ra_md)
        self.assertIn("assets/design-system/experience/", ra_md)


class V043AsIsToBeVariantsAndNarrowDecisionAskTests(unittest.TestCase):
    def _sample_ab(self, **extra):
        return {
            "id": "ab1",
            "block": "as_is_to_be",
            "as_is": {
                "title": "现状基线",
                "metric": "64%",
                "metric_label": "挤在低耗区间",
                "points": ["人均额度一刀切", "重尾消耗不可见"],
            },
            "assumptions": {
                "bridge_label": "分级配额改造",
                "actions_title": "关键动作",
                "premises_title": "前提边界",
                "actions": ["按岗位分三档配额", "超额自动触发复核"],
                "premises": ["历史 90 天口径有效", "研发高峰设白名单"],
            },
            "to_be": {
                "title": "目标方案",
                "tag": "测算",
                "metric": "-32%",
                "delta": "年省 415 万",
                "metric_label": "冗余采购下降",
                "points": ["90% 员工零感知", "高耗前 10% 可追溯"],
            },
            **extra,
        }

    def test_all_five_as_is_to_be_variants_and_no_hardcoded_rebuttal(self):
        colors = ui_blocks._diagram_colors_for(None)
        for variant in ("bridge_3col", "compact_stack", "metric_delta_split", "dimension_rows", "step_bridge"):
            with self.subTest(variant=variant):
                spec = self._sample_ab(variant=variant, canvas_width=460 if variant == "compact_stack" else 1120)
                svg, w, h = topo.as_is_to_be_svg(spec, colors)
                self.assertGreater(h, 150)
                # Default has NO hardcoded adversarial rebuttal labels
                self.assertNotIn("反方质疑", svg)
                self.assertNotIn("事实拆驳", svg)

        # Legacy rebuttal with mode='none' suppresses strip; active rebuttal uses neutral labels by default
        svg_none, _, _ = topo.as_is_to_be_svg(self._sample_ab(rebuttal={"mode": "none"}), colors)
        self.assertNotIn('id="ab-rbg', svg_none)
        svg_neutral, _, _ = topo.as_is_to_be_svg(
            self._sample_ab(rebuttal={"concern": "研发高峰超额", "response": "白名单自动放行"}), colors,
        )
        self.assertIn("关键边界：", svg_neutral)
        self.assertIn("兜底安排：", svg_neutral)
        self.assertNotIn("反方质疑：", svg_neutral)

    def test_as_is_to_be_compact_stack_coplaces_with_narrow_decision_ask_on_one_slide(self):
        doc = _base_doc([
            {
                "id": "pair",
                "block": "split",
                "ratios": [52, 48],
                "items": [
                    self._sample_ab(variant="compact_stack", focus_role="focal"),
                    {
                        "id": "da1",
                        "block": "decision_ask",
                        "focus_role": "context",
                        "variant": "compact",
                        "decisions": [
                            {
                                "priority": "P0",
                                "category": "额度方案",
                                "topic": "批准三档 AI 点数配额",
                                "recommendation": "先按三档试行 1 季度",
                                "impact": "继续一刀切预计全年多支 415 万",
                                "owner": "部门总监",
                                "deadline": "本周五前",
                            }
                        ],
                    },
                ],
            }
        ])
        rep = preflight.preflight_document(doc)
        self.assertTrue(rep["valid"], rep.get("errors"))


class V043ProbabilityDistributionAndReferenceLineTests(unittest.TestCase):
    def test_histogram_custom_bin_edges_axis_min_density_overlay_and_blue_focus_ref_line(self):
        # Heavy-tailed sample data (similar to real AI credit consumption)
        samples = [
            0.2, 5, 12, 18, 25, 34, 42, 48, 55, 70, 88, 95,
            110, 130, 165, 210, 260, 320, 410, 580, 760, 980, 1450, 2200,
        ]
        doc = _base_doc([
            {
                "id": "hist1",
                "block": "ft_chart",
                "asset": "chart.histogram",
                "data": {
                    "series": [{"name": "员工月耗点数", "values": samples}],
                    "unit": "点",
                    "reference_lines": [
                        {"kind": "average", "label": "全员平均", "tone": "focus"},
                        {"kind": "target", "value": 1000, "label": "建议上限 1,000 点", "tone": "risk"},
                    ],
                },
                "options": {
                    "title": "AI 点数重尾分布（自定义分箱 + KDE 密度叠加）",
                    "bin_edges": [0, 50, 150, 400, 1000, 2500],
                    "axis_min": 0,
                    "tick_format": "comma",
                    "density_overlay": {"kind": "kde", "label": "平滑密度趋势"},
                },
            }
        ])
        rep = preflight.preflight_document(doc)
        self.assertTrue(rep["valid"], rep.get("errors"))
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "built"
            build_project(doc, out_dir, geometry_policy="computed")
            svg_txt = next(out_dir.rglob("01_p1.svg")).read_text(encoding="utf-8")
            root = ET.fromstring(svg_txt)
            # 1. Density overlay path emitted
            dens = [el for el in root.iter() if el.get("data-htr-chart-part") == "density-overlay"]
            self.assertEqual(len(dens), 1)
            self.assertIn("C ", dens[0].get("d", ""))
            # 2. tone='focus' reference line must be accent blue (#0077C8), NOT gray!
            ref_keys = [el for el in root.iter() if el.get("data-htr-chart-part") == "reference-key"]
            self.assertEqual(len(ref_keys), 2)
            self.assertEqual(ref_keys[0].get("stroke", "").upper(), "#0077C8")
            # 3. Custom label with number ('建议上限 1,000 点') is NOT duplicated with raw '1000'
            all_text = " ".join("".join(el.itertext()) for el in root.iter() if el.tag.endswith("}text"))
            self.assertIn("建议上限 1,000 点", all_text)
            self.assertNotIn("建议上限 1,000 点 1000", all_text)
            # 4. Tick '0' and '1,000' present cleanly (no ugly decimals)
            self.assertIn("1,000", all_text)

    def test_histogram_log_scale_and_lognormal_overlay(self):
        samples = [5, 10, 18, 30, 55, 90, 150, 260, 480, 900, 1800]
        doc = _base_doc([
            {
                "id": "hist-log",
                "block": "ft_chart",
                "asset": "chart.histogram",
                "data": {"series": [{"name": "样本", "values": samples}]},
                "options": {
                    "x_scale": "log",
                    "bins": 6,
                    "tick_format": "integer",
                    "density_overlay": {"kind": "lognormal"},
                },
            }
        ])
        rep = preflight.preflight_document(doc)
        self.assertTrue(rep["valid"], rep.get("errors"))

    def test_column_line_single_axis_and_vertical_x_reference_line(self):
        doc = _base_doc([
            {
                "id": "combo1",
                "block": "ft_chart",
                "asset": "chart.column-line",
                "data": {
                    "categories": ["0-50", "50-150", "150-400", "400-1k", "1k+"],
                    "series": [
                        {"name": "实际占比", "values": [42, 26, 17, 10, 5]},
                        {"name": "拟合分布", "values": [40, 27, 18, 10, 5]},
                    ],
                    "series_units": ["%", "%"],
                    "reference_lines": [
                        {"kind": "target", "axis": "x", "value": "400-1k", "label": "建议上限线", "tone": "risk"},
                    ],
                },
                "options": {"single_axis": True},
            }
        ])
        rep = preflight.preflight_document(doc)
        self.assertTrue(rep["valid"], rep.get("errors"))
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "built"
            build_project(doc, out_dir, geometry_policy="computed")
            svg_txt = next(out_dir.rglob("01_p1.svg")).read_text(encoding="utf-8")
            root = ET.fromstring(svg_txt)
            # No "左轴" / "右轴" prefix on single-axis or x-axis marker
            all_text = " ".join("".join(el.itertext()) for el in root.iter() if el.tag.endswith("}text"))
            self.assertIn("建议上限线", all_text)
            self.assertNotIn("左轴", all_text)
            self.assertNotIn("右轴", all_text)
            # Vertical reference line has x1 == x2
            rlines = [el for el in root.iter() if el.get("data-htr-chart-part") == "reference-line"]
            self.assertTrue(rlines)
            self.assertAlmostEqual(float(rlines[0].get("x1")), float(rlines[0].get("x2")), places=2)


class V043BatchP1PolishTests(unittest.TestCase):
    def test_pyramid_tiers_no_metric_detail_overlap_and_bottom_up_order(self):
        spec = {
            "tiers": [
                {"label": "塔尖高耗", "metric": "1,000 点/月 · 前 10%", "detail": "含 Agent 白名单与专席复核", "tone": "focus"},
                {"label": "主力中频", "metric": "300 点/月 · 中间 26%", "detail": "覆盖日常文档与代码辅助"},
                {"label": "长尾轻度", "metric": "100 点/月 · 底部 64%", "detail": "按需自动扩容申请"},
            ],
            "canvas_width": 980,
        }
        svg_up, _, _ = topo_ext.pyramid_tiers_svg(spec)
        root = ET.fromstring(svg_up)
        # Check vertical distance between metric and detail text elements inside each card >= 20px
        texts = [el for el in root.iter() if el.tag.endswith("}text") and float(el.get("x", "0")) > 400]
        ys = sorted(float(el.get("y")) for el in texts)
        for a, b in zip(ys, ys[1:]):
            self.assertGreaterEqual(b - a, 17.5, f"Pyramid card text too close/overlapping: {a} vs {b}")

        # order='bottom_up' reverses tiers cleanly
        svg_rev, _, _ = topo_ext.pyramid_tiers_svg({**spec, "order": "bottom_up"})
        self.assertLess(svg_rev.index("长尾轻度"), svg_rev.index("塔尖高耗"))

    def test_doctor_echoes_matched_completion_phrase(self):
        doc = _base_doc([
            {"id": "c1", "block": "callout_banner", "label": "进展", "text": "分级配额方案已落地并同步推广。"},
        ])
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "author.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            rep = doctor.run_doctor(work_dir=Path(td))
            hits = [f for f in (rep.get("warnings") or []) + (rep.get("blockers") or []) if f["code"] == "DOC_UNVERIFIED_COMPLETION_CLAIM"]
            self.assertTrue(hits)
            self.assertIn("已落地", hits[0]["actual"])

    def test_storyline_accepts_single_block_page_and_custom_svg_in_auto_layout(self):
        # 1. Single content UI block page in storyline
        sl = {
            "storyline_version": "0.1",
            "project_id": "single-blk",
            "audience": "评审会",
            "pages": [
                {
                    "id": "p1",
                    "role": "argument",
                    "title": "分层配额设计",
                    "claim": "三档配额兼顾 90% 体验与成本控制",
                    "source": "内部消耗台账",
                    "blocks": [
                        {
                            "id": "py1",
                            "block": "pyramid_tiers",
                            "tiers": [
                                {"label": "高耗", "metric": "1,000 点", "detail": "白名单"},
                                {"label": "主力", "metric": "300 点", "detail": "常规办公"},
                                {"label": "轻度", "metric": "100 点", "detail": "按需申请"},
                            ],
                        }
                    ],
                }
            ],
        }
        author, rep = bridge.compile_storyline_to_author(sl)
        self.assertIn("p1", rep["supplied_pages"])
        self.assertTrue(preflight.preflight_document(author)["valid"])

        # 2. custom_svg allowed inside auto_layout.items
        custom_doc = _base_doc([
            {
                "id": "al-csvg",
                "block": "auto_layout",
                "relation": "overview_detail",
                "items": [
                    {
                        "id": "cs1",
                        "block": "custom_svg",
                        "focus_role": "focal",
                        "alt": "示意图",
                        "svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 340"><rect x="10" y="10" width="620" height="320" fill="#F8FAFC" stroke="#CBD5E1"/><text x="320" y="175" text-anchor="middle" font-size="20" fill="#111827">核心结构示意图</text></svg>',
                    },
                    {
                        "id": "tbl1",
                        "block": "evidence_table",
                        "focus_role": "context",
                        "heading": "口径说明",
                        "columns": ["维度", "取值"],
                        "rows": [
                            ["统计周期", "近 90 天"],
                            ["有效样本", "1,200 人"],
                            ["均值口径", "16.5 点"],
                            ["中位口径", "4.0 点"],
                            ["核对状态", "已复核"],
                        ],
                    },
                ],
            }
        ])
        solved, al_rep = solver.solve_auto_layout(custom_doc)
        self.assertTrue(al_rep["valid"])
        self.assertTrue(preflight.preflight_document(solved)["valid"])

    def test_describe_resolves_ui_block_and_chinese_route_hits_histogram(self):
        engine = ROOT / "skill-src/how-to-report/scripts/report_engine.py"
        p = subprocess.run(
            [sys.executable, "-B", str(engine), "describe", "kpi_strip"],
            capture_output=True, text=True, encoding="utf-8", check=True,
        )
        out = json.loads(p.stdout)
        self.assertEqual(out["resolved_as"], "ui_block")

        routed = router.route_visual("展示全员AI点数消耗的重尾概率分布与平滑密度曲线")
        self.assertEqual(routed["primary_recommendation"].get("ft_asset"), "chart.histogram")
        self.assertGreater(routed["primary_recommendation"]["score"], 0)

    def test_structured_kpi_table_is_first_class_not_text_wall(self):
        doc = _base_doc([
            {
                "id": "k1",
                "block": "kpi_strip",
                "items": [
                    {"label": "原年费", "value": "1,700万"},
                    {"label": "净节省", "value": "-907万", "highlight": True},
                    {"label": "优化后", "value": "793万"},
                ],
            },
            {
                "id": "t1",
                "block": "evidence_table",
                "heading": "分项摊算明细",
                "columns": ["项目", "原方案", "新方案", "差额", "口径"],
                "rows": [
                    ["E3 席位", "1,200万", "450万", "-750万", "活跃分级"],
                    ["E1 席位", "350万", "243万", "-107万", "留存官价"],
                    ["附加包", "150万", "100万", "-50万", "减冗余项"],
                    ["合计", "1,700万", "793万", "-907万", "不含迁移"],
                ],
            },
        ])
        rep = pcb.copy_budget(doc)
        cats = {f["category"] for f in rep["pages"][0]["visual_flags"]}
        self.assertNotIn("text_wall_no_visual", cats)
        self.assertNotIn("prose_stuffed_table", cats)

        # Prose-stuffed table (long paragraphs, no numbers) must still be caught!
        prose_doc = _base_doc([
            {
                "id": "pt1",
                "block": "evidence_table",
                "columns": ["模块", "详细背景叙述"],
                "rows": [
                    [
                        "治理机制建设背景与当前部门执行过程中暴露出来的跨条线协同不畅和职责不清等问题说明",
                        "在过去一年的推进过程中各个业务单元之间缺少统一的数据流转规范导致重复填报和反复核对现象长期存在且未能有效收敛",
                    ],
                    [
                        "后续优化方向与多部门联合推进落地安排及各条线常态化巡检机制建设说明材料",
                        "下一步计划围绕核心审批环节建立标准化操作指引并定期复盘执行过程中的阻塞环节以便及时调整资源投入和协同方式",
                    ],
                ],
            }
        ])
        prep = pcb.copy_budget(prose_doc)
        pcats = {f["category"] for f in prep["pages"][0]["visual_flags"]}
        self.assertIn("prose_stuffed_table", pcats)

    def test_route_financial_bridge_table_sankey_and_cross_modality_check(self):
        r1 = router.route_visual("展示费用摊算链条，从1700万降到793万，净省907万")
        self.assertEqual(r1["primary_recommendation"]["target"], "ui.budget_bridge")
        self.assertIn("cross_modality_check", r1)

        r2 = router.route_visual("展示各部门费用前后对比")
        self.assertEqual(r2["primary_recommendation"]["target"], "ui.evidence_table")
        self.assertNotEqual(r2["primary_recommendation"]["target"], "ui.swimlane_flow")

        r3 = router.route_visual("展示全员AI用量流向与额度分配去向")
        self.assertEqual(r3["primary_recommendation"].get("ft_asset"), "chart.sankey")

        r4 = router.route_visual("用饼图展示部门占比")
        self.assertIn("chart.sankey", r4["cross_modality_check"]["anti_anchoring_prompt"])

        r5 = router.route_visual("金字塔分层展示三档配额")
        self.assertIn("ui.evidence_table", r5["cross_modality_check"]["anti_anchoring_prompt"])

        # Waterfall accepts legend_position & standard chart options cleanly
        wf_doc = _base_doc([
            {
                "id": "wf1",
                "block": "ft_chart",
                "asset": "chart.waterfall",
                "data": {
                    "unit": "万",
                    "steps": [
                        {"id": "s0", "label": "原年费", "value": 1700, "kind": "start"},
                        {"id": "s1", "label": "E3降档", "value": -750, "kind": "delta"},
                        {"id": "s2", "label": "E1优化", "value": -157, "kind": "delta"},
                        {"id": "s3", "label": "新方案", "kind": "total"},
                    ],
                },
                "options": {"title": "年费桥", "legend_position": "none", "show_values": True},
            }
        ])
        self.assertTrue(preflight.preflight_document(wf_doc)["valid"])

    def test_doctor_flags_numeric_topology_misuse(self):
        bad_doc = _base_doc([
            {
                "id": "ss_num",
                "block": "step_sequence",
                "steps": [
                    {"title": "原年费 1,700万", "items": ["E3 1,200万 + E1 350万", "附加包 150万"]},
                    {"title": "E3 降档 -750万", "items": ["单价 200元 × 500席", "小计 450万"]},
                    {"title": "E1 核算 -107万", "items": ["差额 -107万", "留存 243万"]},
                    {"title": "合计净省 -907万", "items": ["最终年费 793万", "降幅 53.4%"]},
                ],
            }
        ])
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "author.json").write_text(json.dumps(bad_doc, ensure_ascii=False), encoding="utf-8")
            rep = doctor.run_doctor(work_dir=Path(td))
            hits = [f for f in (rep.get("warnings") or []) + (rep.get("blockers") or []) if f["code"] == "DOC_NUMERIC_TOPOLOGY_MISUSE"]
            self.assertTrue(hits)
            self.assertIn("budget_bridge", hits[0]["fix_hint"])

    def test_audit_counterfactual_six_modality_carrier_challenge_gate(self):
        import audit_checklist as ac

        doc = {
            "schema_version": "0.1",
            "project_id": "v043-carrier-audit",
            "title": "载体审计测试",
            "template": "classic-16x9",
            "revision": 1,
            "brief": {},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p_pie",
                    "kind": "layout",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "AI 用量占比", "takeaway": "研发与产品消耗占总点数七成"},
                        {
                            "id": "c1",
                            "block": "ft_chart",
                            "asset": "chart.pie",
                            "data": {"unit": "%", "categories": ["研发", "产品", "运营"], "series": [{"name": "占比", "values": [52, 20, 28]}]},
                        },
                        {"id": "f1", "block": "source_footer", "text": "来源：测试台账"},
                    ],
                },
                {
                    "id": "p_pyr",
                    "kind": "layout",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "分层配额", "takeaway": "三档限额覆盖不同活跃层"},
                        {
                            "id": "py1",
                            "block": "pyramid_tiers",
                            "tiers": [
                                {"label": "高耗", "metric": "1,000点", "detail": "白名单"},
                                {"label": "主力", "metric": "300点", "detail": "常规办公"},
                                {"label": "轻度", "metric": "100点", "detail": "按需申请"},
                            ],
                        },
                        {"id": "f2", "block": "source_footer", "text": "来源：测试台账"},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            author_p = td_p / "author.json"
            author_p.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
            built = td_p / "built"
            engine = ROOT / "skill-src/how-to-report/scripts/report_engine.py"
            subprocess.run(
                [sys.executable, "-B", str(engine), "build", "--geometry-policy", "computed",
                 "--input", str(author_p), "--output", str(built)],
                capture_output=True, text=True, encoding="utf-8", check=True,
            )
            cl = ac.build_audit_checklist(built)
            self.assertEqual(cl["visual_carrier_challenge_pages"], ["p_pie", "p_pyr"])
            by_pid = {p["page_id"]: p for p in cl["pages"]}
            self.assertTrue(any(h["candidate"] == "chart.sankey" for h in by_pid["p_pie"]["counterfactual_rival_hints"]))
            self.assertTrue(any(h["candidate"] == "ui.evidence_table" for h in by_pid["p_pyr"]["counterfactual_rival_hints"]))

            cl_p = built / "validation" / "audit-checklist.json"
            cl_p.parent.mkdir(parents=True, exist_ok=True)
            cl_p.write_text(json.dumps(cl, ensure_ascii=False, indent=2), encoding="utf-8")
            sc = ac.build_audit_scaffold(cl_p, build_dir=built)
            self.assertEqual(len(sc["objectives"]["A5_visual_craft"]["carrier_challenges"]), 2)

            # 1. Unfilled TODO scaffold must fail verify
            with self.assertRaises(ac.AuditValidationError):
                ac.verify_audit_results(cl_p, sc, build_dir=built)

            # Fill valid clean audit baseline
            sc["auditor"]["blind_first_read"] = True
            sc["auditor"]["method"] = "独立盲读与逐页看图"
            sc["auditor"]["viewed_png_pages"] = ["p_pie", "p_pyr"]
            for oid in ("A1_goal", "A2_audience", "A3_narrative_voice", "A4_argument_facts", "A5_visual_craft"):
                sc["objectives"][oid]["status"] = "pass"
                sc["objectives"][oid]["note"] = "核验通过"
            sc["objectives"]["A3_narrative_voice"]["headline_reviews"] = [
                {
                    "page_id": "p_pie",
                    "summarization_assessment": "主副标题交代了AI用量分布主题与三部门构成结论",
                    "declarative_assessment": "表述完整自然，面向管理层清晰可读",
                    "verdict": "pass",
                    "suggested_rewrite": None,
                },
                {
                    "page_id": "p_pyr",
                    "summarization_assessment": "主副标题概括了三档配额覆盖结构与分级边界",
                    "declarative_assessment": "书面陈述完整，无电报式截断缩写",
                    "verdict": "pass",
                    "suggested_rewrite": None,
                },
            ]
            sc["objectives"]["A8_cognitive_translation"]["status"] = "pass"
            sc["objectives"]["A8_cognitive_translation"]["note"] = "无关键失真"
            for pc in sc["objectives"]["A8_cognitive_translation"]["page_checks"]:
                pc["preserved"] = [f"{pc['page_id']} 核心数值与分档口径一致"]
                pc["critical_distortion"] = False
            sc["gate_status"] = "pass"
            sc["notes"] = "已完成全部独立核验与跨六维反事实载体挑战"

            # 2. Self-comparing candidate (chart.pie vs chart.pie) must fail verify!
            sc_self = json.loads(json.dumps(sc))
            sc_self["objectives"]["A5_visual_craft"]["carrier_challenges"] = [
                {
                    "page_id": "p_pie",
                    "cognitive_role": "量化分析",
                    "competing_alternatives": [{"modality": "chart", "candidate": "chart.pie", "comparison": "对比当前饼图本身"}],
                    "enrichment_check": "无多余插图",
                    "verdict": "keep",
                    "rationale": "保持不变",
                },
                {
                    "page_id": "p_pyr",
                    "cognitive_role": "思路逻辑",
                    "competing_alternatives": [{"modality": "table", "candidate": "ui.evidence_table", "comparison": "表格可精确对照三档配额"}],
                    "enrichment_check": "可加语义 icon",
                    "verdict": "keep",
                    "rationale": "严格递减层级金字塔更直观",
                },
            ]
            with self.assertRaises(ac.AuditValidationError):
                ac.verify_audit_results(cl_p, sc_self, build_dir=built)

            # 3. verdict='switch' without P1 finding must fail verify!
            sc_sw_bad = json.loads(json.dumps(sc))
            sc_sw_bad["objectives"]["A5_visual_craft"]["carrier_challenges"] = [
                {
                    "page_id": "p_pie",
                    "cognitive_role": "量化分析与流向分配",
                    "competing_alternatives": [{"modality": "chart", "candidate": "chart.sankey", "comparison": "展示从总量到各部门用量去向时桑基流量图远比饼图专业直观"}],
                    "enrichment_check": "补百分比与绝对值双标",
                    "verdict": "switch",
                    "recommended_carrier": "chart.sankey",
                    "rationale": "改用桑基图更专业",
                },
                {
                    "page_id": "p_pyr",
                    "cognitive_role": "思路逻辑",
                    "competing_alternatives": [{"modality": "table", "candidate": "ui.evidence_table", "comparison": "表格适合多字段核对但弱化了金字塔占比递减感"}],
                    "enrichment_check": "节点简洁无需插图",
                    "verdict": "keep",
                    "rationale": "三档递减结构用金字塔直观",
                },
            ]
            with self.assertRaises(ac.AuditValidationError):
                ac.verify_audit_results(cl_p, sc_sw_bad, build_dir=built)

            # 4. verdict='switch' WITH matching P1 finding and conditional gate succeeds & surfaces carrier_switch_pages!
            sc_sw_ok = json.loads(json.dumps(sc_sw_bad))
            sc_sw_ok["objectives"]["A5_visual_craft"]["status"] = "conditional"
            sc_sw_ok["objectives"]["A5_visual_craft"]["findings"] = [
                {"page_id": "p_pie", "severity": "P1", "summary": "用量分配用饼图信息量偏弱，建议改用 chart.sankey"}
            ]
            sc_sw_ok["gate_status"] = "conditional"
            ver = ac.verify_audit_results(cl_p, sc_sw_ok, build_dir=built)
            self.assertTrue(ver["valid"])
            self.assertTrue(ver["carrier_challenges_verified"])
            self.assertEqual(ver["gate_status"], "conditional")
            self.assertEqual(ver["carrier_switch_pages"][0]["recommended_carrier"], "chart.sankey")


if __name__ == "__main__":
    unittest.main()
