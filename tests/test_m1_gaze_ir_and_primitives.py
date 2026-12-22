"""Regression tests for M1 (Phase D Elevated First): Cognitive-Gaze IR & 4 Native Gaze Primitives."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED = ROOT / "skill-src" / "shared" / "scripts"
for p in (SCRIPTS, SHARED):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from presentation_compiler import build_project
from presentation_gaze_ir import (
    extract_deck_gaze_ir,
    recommended_language_strategy,
    validate_page_gaze_ir,
)
from presentation_preflight import preflight_document
from presentation_ui_blocks import UI_BLOCKS, ui_block_catalog
from ppt_runtime import check_project, export_project
from report_ppt import read_json


def _make_gaze_deck() -> dict:
    return {
        "schema_version": "0.1",
        "project_id": "m1-gaze-primitives-test",
        "revision": 1,
        "brief": {
            "audience": "星云智行经营管理委员会",
            "decision_goal": "宣导 2027 全渠道增长战略与四步用户跃迁路径",
            "language": "zh-CN",
            "palette_id": "classic",
            "design_profile": "report-14pt",
        },
        "sources": [{"id": "src-l1", "label": "星云智行 2027 增长规划（L1）"}],
        "facts": {},
        "pages": [
            {
                "id": "p1-radial",
                "kind": "layout",
                "intent": "analysis",
                "job": "中心发散展示四大增长引擎",
                "notes": "中心为全域智能获客中枢，辐射四大引擎并聚焦内容私域矩阵。",
                "gaze_pattern": {
                    "mode": "radial_focus",
                    "entry_anchor": "center",
                    "flow_backbone": "radial_spokes",
                    "intervention_strength": "strong",
                    "language_strategy": "zh_holistic_multinuclear",
                },
                "deductive_hops": [
                    {"hop": 1, "role": "anchor", "block_id": "p1-rad", "label": "全域获客中枢 120 万目标", "raises_question": "120 万线索由哪四大引擎构成？", "answers_hop": None, "carrier": "gaze_diagram"},
                    {"hop": 2, "role": "proof", "block_id": "p1-rad", "label": "内容私域贡献 42% 居首", "raises_question": None, "answers_hop": 1, "carrier": "gaze_diagram"},
                ],
                "blocks": [
                    {"id": "p1-hdr", "block": "slide_header", "kicker": "增长全景", "title": "全域获客中枢驱动四大引擎，内容私域贡献 42% 居首位", "takeaway": "2027 年度目标 120 万线索，核心资源向高转化内容私域与老客裂变倾斜", "takeaway_size": 18.67},
                    {
                        "id": "p1-rad",
                        "block": "radial_focus_map",
                        "center": {"title": "全域智能获客中枢", "metric": "年度线索 120 万"},
                        "branches": [
                            {"name": "内容私域矩阵", "share": "42%", "metric": "50.4 万线索", "note": "2027 核心攻坚主引擎", "highlight": True},
                            {"name": "直营体验店", "share": "26%", "metric": "31.2 万线索", "note": "一二线核心商圈覆盖 85 城"},
                            {"name": "老客推荐裂变", "share": "19%", "metric": "22.8 万线索", "note": "低成本高信任转化源"},
                            {"name": "生态联名获客", "share": "13%", "metric": "15.6 万线索", "note": "金融与充换电联合导流"},
                        ],
                    },
                    {"id": "p1-foot", "block": "source_footer", "text": "来源：星云智行 2027 增长规划（L1）。"},
                ],
            },
            {
                "id": "p2-kappa",
                "kind": "layout",
                "intent": "analysis",
                "job": "κ-Curve S 形曲线呈现四步用户跃迁与转化卡点",
                "notes": "试驾到成交 20% 低于行业头部 28%，为首要攻坚卡点。",
                "gaze_pattern": {
                    "mode": "kappa_flow",
                    "entry_anchor": "left_edge",
                    "flow_backbone": "s_curve",
                    "intervention_strength": "strong",
                },
                "deductive_hops": [
                    {"hop": 1, "role": "claim", "block_id": "p2-hdr", "label": "试驾转成交 20% 为最大卡点", "raises_question": "全链路四步各环转化如何？", "answers_hop": None, "carrier": "prose"},
                    {"hop": 2, "role": "proof", "block_id": "p2-kf", "label": "四步曲线逐级定位 03 首单成交卡点", "raises_question": None, "answers_hop": 1, "carrier": "gaze_diagram"},
                ],
                "blocks": [
                    {"id": "p2-hdr", "block": "slide_header", "kicker": "用户跃迁", "title": "试驾至首单成交仅 20%，落后行业头部 8pp 成首要卡点", "takeaway": "线索触达与复购表现稳健，破局重点须锁定试驾后 24 小时跟进转化", "takeaway_size": 18.67},
                    {
                        "id": "p2-kf",
                        "block": "kappa_flow_track",
                        "variant": "s_curve",
                        "stages": [
                            {"step": "01", "title": "线索触达", "metric": "120.0 万", "detail": "全渠道统一入池去重"},
                            {"step": "02", "title": "到店试驾", "metric": "14.4 万", "rate": "转化 12%", "detail": "24h 智能邀约排班"},
                            {"step": "03", "title": "首单成交", "metric": "2.88 万", "rate": "20% 卡点", "detail": "较头部 28% 低 8pp", "highlight": True, "tone": "risk"},
                            {"step": "04", "title": "复购裂变", "metric": "1.01 万", "rate": "裂变 35%", "detail": "会员激励反哺入池"},
                        ],
                    },
                    {"id": "p2-foot", "block": "source_footer", "text": "来源：星云智行 2026 全渠道漏斗实测与 2027 规划（L1）。"},
                ],
            },
            {
                "id": "p3-convergent",
                "kind": "layout",
                "intent": "analysis",
                "job": "多源痛点经一体化运营平台汇聚产出双项量化目标",
                "notes": "通过一体化客户运营平台统一解决三大割裂痛点，撬动转化提升与获客降本。",
                "gaze_pattern": {
                    "mode": "convergent_arc",
                    "entry_anchor": "left_edge",
                    "flow_backbone": "convergent_funnel",
                    "intervention_strength": "strong",
                },
                "deductive_hops": [
                    {"hop": 1, "role": "premise", "block_id": "p3-cf", "label": "三大分散痛点制约转化", "raises_question": "如何一揽子化解并带来何种量化收益？", "answers_hop": None, "carrier": "gaze_diagram"},
                    {"hop": 2, "role": "outcome", "block_id": "p3-cf", "label": "一体化平台实现转化 20%→26% 与降本 18%", "raises_question": None, "answers_hop": 1, "carrier": "gaze_diagram"},
                ],
                "blocks": [
                    {"id": "p3-hdr", "block": "slide_header", "kicker": "破题路径", "title": "一体化运营平台化解三大痛点，试驾转化率预计提至 26%", "takeaway": "打通统一 ID、24h 自动跟进与通兑积分，年增首单 8,600 台并降本 18%", "takeaway_size": 18.67},
                    {
                        "id": "p3-cf",
                        "block": "convergent_funnel_arc",
                        "inputs": [
                            {"title": "多渠道线索割裂", "detail": "4 套库口径不一，撞单 17%"},
                            {"title": "试驾跟进滞后", "detail": "首访 52 小时错失黄金窗"},
                            {"title": "权益体系割裂", "detail": "售后与试驾积分未打通"},
                        ],
                        "hub": {"title": "一体化运营平台", "detail": "统一 ID · 24h 跟进 · 通兑积分"},
                        "outcomes": [
                            {"title": "试驾转化率提升", "metric": "20% → 26%", "detail": "+6pp，年增首单 8,600 台", "highlight": True},
                            {"title": "单客获客成本下降", "metric": "−18%", "detail": "压降撞单与裂变降本"},
                        ],
                    },
                    {"id": "p3-foot", "block": "source_footer", "text": "来源：星云智行 2027 平台立项测算（L1）。"},
                ],
            },
            {
                "id": "p4-spatial",
                "kind": "layout",
                "intent": "analysis",
                "job": "建筑空间隐喻展示战略屋分区蓝图",
                "notes": "非矩形多边形空间隐喻展示 2027 增长蓝图与底座。",
                "gaze_pattern": {
                    "mode": "spatial_metaphor",
                    "entry_anchor": "top_band",
                    "flow_backbone": "spatial_zones",
                    "intervention_strength": "subtle",
                },
                "blocks": [
                    {"id": "p4-hdr", "block": "slide_header", "kicker": "空间蓝图", "title": "三大能力专区协同支撑全渠道增长愿景与统一数据基础", "takeaway": "以统一主数据与合规基础为根基，重点建强试驾转化与线索聚合双区", "takeaway_size": 18.67},
                    {
                        "id": "p4-sz",
                        "block": "spatial_zone_canvas",
                        "metaphor": "house",
                        "crown": {"title": "2027 全渠道增长北极星", "subtitle": "转化提效与获客降本双轮驱动"},
                        "zones": [
                            {"title": "线索聚合区", "metric": "120 万", "detail": "全渠道去重归因与分层打标"},
                            {"title": "试驾转化区", "metric": "26%", "detail": "24h 节点跟进，首要攻坚阵地", "highlight": True},
                            {"title": "会员裂变区", "metric": "35%", "detail": "全域积分通兑与老客激励"},
                        ],
                        "foundation": {"title": "统一数据与安全合规基础", "detail": "主数据治理 · 隐私合规 · 实时经营看板"},
                    },
                    {"id": "p4-foot", "block": "source_footer", "text": "来源：星云智行 2027 增长规划（L1）。"},
                ],
            },
        ],
    }


class TestM1GazeIRAndPrimitives(unittest.TestCase):
    def test_01_catalog_registers_all_four_gaze_primitives(self):
        for name in ("kappa_flow_track", "radial_focus_map", "convergent_funnel_arc", "spatial_zone_canvas"):
            self.assertIn(name, UI_BLOCKS)
            rec = ui_block_catalog(name)
            self.assertEqual(rec["block_id"], name)
            self.assertTrue(rec["executable"])

    def test_02_gaze_ir_validation_rules(self):
        self.assertEqual(recommended_language_strategy("en-US"), "en_focal_open_rail")
        self.assertEqual(recommended_language_strategy("zh-CN"), "zh_holistic_multinuclear")

        bad_radial = {
            "id": "bad1",
            "gaze_pattern": {"mode": "radial_focus", "entry_anchor": "top_left", "flow_backbone": "radial_spokes"},
            "blocks": [],
        }
        res_rad = validate_page_gaze_ir(bad_radial)
        self.assertFalse(res_rad["valid"])
        self.assertTrue(any("entry_anchor" in e for e in res_rad["errors"]))

        bad_hops = {
            "id": "bad2",
            "blocks": [{"id": "b1", "block": "kpi_strip"}],
            "deductive_hops": [
                {"hop": 1, "role": "claim", "block_id": "b1", "label": "Claim", "answers_hop": 2},
                {"hop": 2, "role": "proof", "block_id": "missing_blk", "label": "Proof", "answers_hop": 1},
            ],
        }
        res_hops = validate_page_gaze_ir(bad_hops)
        self.assertFalse(res_hops["valid"])
        self.assertTrue(any("answers_hop" in e for e in res_hops["errors"]))
        self.assertTrue(any("unknown block_id" in e for e in res_hops["errors"]))

    def test_03_full_build_and_native_ooxml_export_all_four_gaze_primitives(self):
        doc = _make_gaze_deck()
        ir_summary = extract_deck_gaze_ir(doc)
        self.assertTrue(ir_summary["valid"], msg=ir_summary["errors"])
        self.assertEqual(ir_summary["gaze_ir_page_count"], 4)
        self.assertEqual(len(ir_summary["gaze_block_pages"]), 4)

        pf = preflight_document(doc, collect_all_errors=True)
        self.assertTrue(pf["valid"], msg=pf.get("errors"))

        with tempfile.TemporaryDirectory() as td:
            out_dir = pathlib.Path(td) / "built"
            pptx_path = pathlib.Path(td) / "gaze_test.pptx"
            report = build_project(doc, out_dir, geometry_policy="computed", for_audience=True)
            self.assertEqual(len(report["pages"]), 4)
            toks = read_json(out_dir / "tokens.json")
            check_project(out_dir, toks)
            export_project(out_dir, pptx_path, toks)
            self.assertTrue(pptx_path.is_file())

            with ZipFile(pptx_path, "r") as zf:
                slides = sorted(n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
                self.assertEqual(len(slides), 4)
                combined_xml = "\n".join(zf.read(s).decode("utf-8", errors="ignore") for s in slides)
                # Confirm native DrawingML cubic Beziers from κ-Curves and zero raster fallback images
                self.assertIn("cubicBezTo", combined_xml)
                self.assertIn("grpSp", combined_xml)
                media_pngs = [n for n in zf.namelist() if n.startswith("ppt/media/") and n.endswith(".png")]
                self.assertEqual(media_pngs, [], msg=f"Expected 100% native editable shapes, found raster media: {media_pngs}")


if __name__ == "__main__":
    unittest.main()
