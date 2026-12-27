"""Regression & architectural governance tests for v1.0.1 / v0.52.8:
  1. Complete recursive AST _estimate_block_height (prevents custom_svg crushing below photo strips)
  2. Single narrow-waist tokens.shape.cardRadius enforcement across all built-in diagrams + SSOT check_svg/doctor
  3. Substantive leaf(image) visual anchor recognition in copy_budget (no false DOC_TEXT_WALL)
  4. Deep structural _sig(b) in DOC_DECK_SKELETON_REPETITION (no false collision on varied split[column|column])
  5. Multi-line <tspan> vertical overlap detection & narrow-ASCII precision in inspect_svg_governance / doctor
  6. Preattentive all-highlight guard (DOC_DECORATIVE_HIGHLIGHT_SATURATION) & cycle_loop_svg visual upgrade
  7. Five-axis academic advisory consulting methodology wiring, cleanliness & zero case hardcoding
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
SRC = PROJECT / "skill-src"
SHARED = SRC / "shared"
OWN = SRC / "how-to-report"
ENGINE = OWN / "scripts" / "report_engine.py"

sys.path.insert(0, str(SHARED / "scripts"))
sys.path.insert(0, str(OWN / "scripts"))

from presentation_copy_budget import copy_budget, voice_flags  # noqa: E402
from presentation_doctor import run_doctor  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS, _estimate_block_height, lower_ui_block  # noqa: E402
from presentation_ui_diagrams import diagram_colors  # noqa: E402
from presentation_ui_topologies import cycle_loop_svg  # noqa: E402
from presentation_zero_path import (  # noqa: E402
    check_svg,
    classify_peer_color_equity,
    inspect_svg_governance,
    inspect_svg_peer_color_equity,
    normalize_svg_card_radius,
)


def _sharp_tokens() -> dict:
    return {
        "shape": {"cardRadius": 0},
        "color": {
            "primary": "#333F48",
            "secondary": "#0077C8",
            "danger": "#CB333B",
            "text": "#111827",
            "muted": "#5A6672",
            "neutral": "#D4DEE7",
            "accentSurface": "#F6F8FA",
            "border": "#D4DEE7",
            "accent": "#0077C8",
        },
        "font": {"families": {"body": "Microsoft YaHei"}},
    }


class TestV0528AdvisoryAndEngineGovernance(unittest.TestCase):
    # ------------------------------------------------------------------
    # 1. Recursive AST Height Estimation (Bug 1)
    # ------------------------------------------------------------------
    def test_01_recursive_ast_height_estimation_prevents_custom_svg_crushing(self):
        photo_strip = {
            "id": "top-photos",
            "block": "split",
            "ratios": [33, 34, 33],
            "gap": 12,
            "items": [
                {
                    "id": f"p{i}",
                    "type": "column",
                    "gap": 4,
                    "padding": [5, 5, 5, 5],
                    "children": [
                        {"id": f"p{i}-img", "type": "leaf", "height": 92, "element": {"type": "image", "path": "a.jpg"}},
                        {"id": f"p{i}-cap", "type": "leaf", "element": {"type": "text", "role": "caption", "text": "工厂实拍说明"}},
                    ],
                }
                for i in range(3)
            ],
        }
        est = _estimate_block_height(photo_strip, 1180.0)
        self.assertIsNotNone(est)
        self.assertGreaterEqual(est, 110.0)
        self.assertLessEqual(est, 165.0)

        # Row and aspect-ratio leaf recursion
        row_node = {
            "id": "r1",
            "type": "row",
            "ratios": [1, 1],
            "gap": 12,
            "children": [
                {"id": "a", "type": "leaf", "width": 200, "aspect_ratio": 2.0, "element": {"type": "image", "path": "a.png"}},
                {"id": "b", "type": "leaf", "height": 140, "element": {"type": "image", "path": "b.png"}},
            ],
        }
        self.assertAlmostEqual(_estimate_block_height(row_node, 500.0), 140.0, places=2)

        # End-to-end measure: custom_svg below photo_strip gets full width (~1180px), not crushed to 209.5px height
        with tempfile.TemporaryDirectory(prefix="htr-ast-h-") as td:
            root = Path(td)
            # Create a tiny valid 1x1 PNG placeholder
            import base64
            png_bytes = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
            )
            (root / "photo.png").write_bytes(png_bytes)
            svg_body = (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 308" width="1160" height="308">'
                '<rect x="0" y="0" width="1160" height="308" fill="#FFFFFF" stroke="#D4DEE7" stroke-width="1"/>'
                '<text x="24" y="40" font-family="Microsoft YaHei" font-size="13" fill="#111827">矩阵标题字号验证</text>'
                "</svg>"
            )
            (root / "matrix.svg").write_text(svg_body, encoding="utf-8")
            author = {
                "schema_version": "0.1",
                "project_id": "ast-height-test",
                "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt"},
                "sources": [],
                "facts": {},
                "pages": [{
                    "id": "p1",
                    "kind": "layout",
                    "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "01", "title": "测试主标题", "takeaway": "测试副标题"},
                        {
                            "id": "photos",
                            "block": "split",
                            "ratios": [33, 34, 33],
                            "gap": 12,
                            "items": [
                                {
                                    "id": f"ph{i}",
                                    "type": "column",
                                    "gap": 4,
                                    "padding": [5, 5, 5, 5],
                                    "children": [
                                        {"id": f"ph{i}-i", "type": "leaf", "height": 92, "element": {"type": "image", "path": "photo.png"}},
                                        {"id": f"ph{i}-c", "type": "leaf", "element": {"type": "text", "role": "caption", "text": f"实拍 {i}"}},
                                    ],
                                }
                                for i in range(3)
                            ],
                        },
                        {"id": "mat", "block": "custom_svg", "svg_path": "matrix.svg", "aspect_ratio": 3.766},
                        {"id": "f1", "block": "source_footer", "text": "来源：合成验证。"},
                    ],
                }],
            }
            (root / "author.json").write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "measure", "--compact", "--input", "author.json"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            res = json.loads(proc.stdout)
            self.assertTrue(res["valid"])

    # ------------------------------------------------------------------
    # 2. Single Narrow-Waist cardRadius Enforcement + SSOT check_svg/doctor (Bug 2)
    # ------------------------------------------------------------------
    def test_02_narrow_waist_card_radius_governs_all_builtin_diagrams_and_preserves_stadium_pills(self):
        sample_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 240">'
            '<defs><clipPath id="cp"><rect x="0" y="0" width="600" height="240" rx="12"/></clipPath></defs>'
            '<rect id="card" x="10" y="10" width="260" height="120" rx="8" ry="8" fill="#FFFFFF"/>'
            '<rect id="rail" x="10" y="14" width="4" height="112" rx="2" fill="#0077C8"/>'
            '<rect id="raci-stadium" x="300" y="20" width="52" height="27" rx="13.5" fill="#0077C8"/>'
            '<rect id="dot" x="400" y="20" width="16" height="16" rx="8" fill="#333F48"/>'
            "</svg>"
        )
        out = normalize_svg_card_radius(sample_svg, 0.0)
        root = ET.fromstring(out)
        by_id = {el.get("id"): el for el in root.iter() if el.get("id")}
        self.assertIsNone(by_id["card"].get("rx"))
        self.assertIsNone(by_id["card"].get("ry"))
        # Thin rail, compact RACI stadium pill, geometric circle, and defs clipPath preserved!
        self.assertEqual(by_id["rail"].get("rx"), "2")
        self.assertEqual(by_id["raci-stadium"].get("rx"), "13.5")
        self.assertEqual(by_id["dot"].get("rx"), "8")

        # Built-in diagram blocks lowered with cardRadius=0 produce zero rounded card/container rects
        toks = _sharp_tokens()
        for blk_name in ("business_capability_map", "cycle_loop", "option_cards", "status_track", "step_sequence"):
            with self.subTest(block=blk_name):
                node = lower_ui_block(UI_BLOCKS[blk_name]["example"], tokens=toks)
                svg_txt = node["element"]["svg"]
                gov = inspect_svg_governance(svg_txt, card_radius=0.0)
                self.assertEqual(gov["rounded_rect_count"], 0, f"{blk_name} leaked rounded rects: {gov['rounded_rects']}")

    def test_03_check_svg_cli_and_doctor_enforce_card_radius_and_skip_illustrations(self):
        with tempfile.TemporaryDirectory(prefix="htr-cr-") as td:
            root = Path(td)
            rounded_svg = (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 580 300" width="580" height="300">'
                '<rect x="10" y="10" width="560" height="280" rx="8" fill="#FFFFFF" stroke="#D4DEE7"/>'
                '<text x="30" y="50" font-size="18" fill="#111827">圆角卡片检测</text>'
                "</svg>"
            )
            sharp_svg = rounded_svg.replace(' rx="8"', "")
            (root / "rounded.svg").write_text(rounded_svg, encoding="utf-8")
            (root / "sharp.svg").write_text(sharp_svg, encoding="utf-8")

            # CLI check-svg --card-radius 0 catches rounded.svg and passes sharp.svg
            r_bad = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "check-svg",
                 "--svg", "rounded.svg", "--slot-width", "580", "--slot-height", "300", "--card-radius", "0"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_bad.returncode, 1)
            bad_out = json.loads(r_bad.stdout)
            self.assertFalse(bad_out["valid"])
            self.assertEqual(bad_out["rounded_rect_count"], 1)

            r_ok = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "check-svg",
                 "--svg", "sharp.svg", "--slot-width", "580", "--slot-height", "300", "--card-radius", "0"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
            self.assertTrue(json.loads(r_ok.stdout)["valid"])

            # Doctor emits DOC_SVG_RADIUS_MISMATCH on diagram custom_svg, skips role="illustration", clean on sharp_svg
            author = {
                "schema_version": "0.1",
                "project_id": "cr-doc-test",
                "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "unit test"},
                "sources": [],
                "facts": {},
                "pages": [
                    {
                        "id": "p1-rounded",
                        "kind": "layout",
                        "intent": "analysis",
                        "blocks": [
                            {"id": "h1", "block": "slide_header", "title": "测试圆角检测"},
                            {"id": "s1", "block": "custom_svg", "svg_path": "rounded.svg"},
                            {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                        ],
                    },
                    {
                        "id": "p2-illu",
                        "kind": "layout",
                        "intent": "analysis",
                        "blocks": [
                            {"id": "h2", "block": "slide_header", "title": "插画豁免验证"},
                            {"id": "s2", "block": "custom_svg", "role": "illustration", "svg_path": "rounded.svg"},
                            {"id": "f2", "block": "source_footer", "text": "来源：测试。"},
                        ],
                    },
                    {
                        "id": "p3-sharp",
                        "kind": "layout",
                        "intent": "analysis",
                        "blocks": [
                            {"id": "h3", "block": "slide_header", "title": "直角合规验证"},
                            {"id": "s3", "block": "custom_svg", "svg_path": "sharp.svg"},
                            {"id": "f3", "block": "source_footer", "text": "来源：测试。"},
                        ],
                    },
                ],
            }
            ap = root / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
            cr_warns = [w for w in rep["warnings"] if w["code"] == "DOC_SVG_RADIUS_MISMATCH"]
            self.assertEqual([w["page_id"] for w in cr_warns], ["p1-rounded"])

    # ------------------------------------------------------------------
    # 3. Substantive leaf(image) Visual Anchor in copy_budget (Bug 3)
    # ------------------------------------------------------------------
    def test_04_image_rich_slides_never_false_fire_text_wall_while_pure_text_still_does(self):
        img_pages = [
            {
                "id": f"p{i}",
                "kind": "layout",
                "intent": "analysis",
                "blocks": [
                    {"id": f"h{i}", "block": "slide_header", "title": f"图文实景案例页 {i}"},
                    {"id": f"sp{i}", "block": "split", "ratios": [50, 50], "items": [
                        {"id": f"img{i}", "type": "leaf", "height": 180, "element": {"type": "image", "path": f"real_{i}.jpg"}},
                        {"id": f"cb{i}", "block": "callout_banner", "text": "本页结合外部官方产线实拍与一线研发软件实机界面，详细拆解跨部门业务流落地机制与量化降本提效结果，同时保留完整边界说明与合规红线控制要点供管理层审阅核查。"},
                    ]},
                    {"id": f"f{i}", "block": "source_footer", "text": "来源：公开资料。"},
                ],
            }
            for i in range(1, 5)
        ]
        cb_img = copy_budget({"pages": img_pages})
        self.assertEqual(
            [p["page_id"] for p in cb_img["pages"] if any(f["category"] == "text_wall_no_visual" for f in p["visual_flags"])],
            [],
        )
        self.assertFalse(any(f["category"] == "deck_pure_text_wall" for f in cb_img["deck_visual_flags"]))

        # Pure text wall (raw layout text frames, 0 images/charts/diagrams, >=90 chars) must STILL be flagged
        wall_pages = [
            {
                "id": f"tw{i}",
                "kind": "layout",
                "intent": "analysis",
                "layout": {
                    "id": f"col{i}",
                    "type": "column",
                    "children": [
                        {"id": f"t1{i}", "type": "leaf", "element": {"type": "text", "role": "title", "text": f"纯文字墙页 {i}"}},
                        {"id": f"t2{i}", "type": "leaf", "element": {"type": "text", "role": "body", "text": "本页全部由未经视觉整理的纯文字段落堆积而成，缺乏任何指标锚点、逻辑拓扑、统计图表、结构化数据表或真实照片图证，导致听众阅读成本陡增且无法在五秒内建立空间认知结构，属于典型文本墙反例。"}},
                    ],
                },
            }
            for i in range(1, 5)
        ]
        cb_wall = copy_budget({"pages": wall_pages})
        flagged = [p["page_id"] for p in cb_wall["pages"] if any(f["category"] == "text_wall_no_visual" for f in p["visual_flags"])]
        self.assertEqual(len(flagged), 4)
        self.assertTrue(any(f["category"] == "deck_pure_text_wall" for f in cb_wall["deck_visual_flags"]))

    # ------------------------------------------------------------------
    # 4. Deep Structural _sig(b) in DOC_DECK_SKELETON_REPETITION (Bug 4)
    # ------------------------------------------------------------------
    def test_05_deep_skeleton_signature_avoids_false_repetition_on_diverse_two_col_layouts(self):
        with tempfile.TemporaryDirectory(prefix="htr-skel-") as td:
            root = Path(td)
            svg_ok = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"><rect x="0" y="0" width="400" height="200" fill="#FFFFFF"/><text x="20" y="40" font-size="18">示例</text></svg>'
            pages = [
                # Page 1: split[column(img+svg) | column(img+callout)]
                {"id": "p1", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "版式一：左图加表右文"},
                    {"id": "s1", "block": "split", "items": [
                        {"id": "c1", "type": "column", "children": [
                            {"id": "i1", "type": "leaf", "height": 140, "element": {"type": "image", "path": "a.jpg"}},
                            {"id": "g1", "block": "custom_svg", "svg": svg_ok},
                        ]},
                        {"id": "c2", "type": "column", "children": [
                            {"id": "b1", "block": "callout_banner", "text": "说明"},
                        ]},
                    ]},
                    {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                ]},
                # Page 2: split[column(svg) | column(split[img|img] + callout + svg)]
                {"id": "p2", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "版式二：左图右双照加流程"},
                    {"id": "s2", "block": "split", "items": [
                        {"id": "c3", "type": "column", "children": [{"id": "g2", "block": "custom_svg", "svg": svg_ok}]},
                        {"id": "c4", "type": "column", "children": [
                            {"id": "sp2", "block": "split", "items": [
                                {"id": "i2a", "type": "leaf", "height": 120, "element": {"type": "image", "path": "a.jpg"}},
                                {"id": "i2b", "type": "leaf", "height": 120, "element": {"type": "image", "path": "b.jpg"}},
                            ]},
                            {"id": "g3", "block": "custom_svg", "svg": svg_ok},
                        ]},
                    ]},
                    {"id": "f2", "block": "source_footer", "text": "来源：测试。"},
                ]},
                # Page 3: split[column(img) | column(callout + table)]
                {"id": "p3", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "h3", "block": "slide_header", "title": "版式三：左大图右三卡"},
                    {"id": "s3", "block": "split", "items": [
                        {"id": "c5", "type": "column", "children": [
                            {"id": "i3", "type": "leaf", "height": 260, "element": {"type": "image", "path": "c.jpg"}},
                        ]},
                        {"id": "c6", "type": "column", "children": [
                            {"id": "t3", "block": "evidence_table", "columns": ["项", "值"], "rows": [["甲", "10"]]},
                        ]},
                    ]},
                    {"id": "f3", "block": "source_footer", "text": "来源：测试。"},
                ]},
            ]
            ap = root / "author.json"
            ap.write_text(json.dumps({
                "schema_version": "0.1", "project_id": "skel-diverse", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "unit test"},
                "sources": [], "facts": {}, "pages": pages,
            }, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
            self.assertEqual([w for w in rep["warnings"] if w["code"] == "DOC_DECK_SKELETON_REPETITION"], [])

    # ------------------------------------------------------------------
    # 5. Multi-Line <tspan> Collision + Narrow-ASCII Precision (Bug 5)
    # ------------------------------------------------------------------
    def test_06_tspan_multiline_overlap_detected_and_inline_leadin_spared(self):
        # Exact p4_bcg_102070 collision pattern: line 2 wrapped via <tspan dy="18"> hits next row at y=110
        colliding_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 200" width="540" height="200">'
            '<rect x="0" y="0" width="540" height="200" fill="#FFFFFF"/>'
            '<text x="30" y="92" font-size="16"><tspan x="30" dy="0">20% 平台规则：统一接口</tspan>'
            '<tspan x="30" dy="18">具）。</tspan></text>'
            '<text x="30" y="112" font-size="16" font-weight="700">70% 流程与人：重塑协作</text>'
            "</svg>"
        )
        gov_bad = inspect_svg_governance(colliding_svg, slot_width=540, slot_height=200)
        self.assertFalse(gov_bad["valid"])
        self.assertGreaterEqual(gov_bad["overlap_count"], 1)

        # Inline same-baseline <tspan> + narrow-ASCII bold lead-in followed by body text at x=114.3 -> 0 false overlaps
        clean_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 630 152" width="630" height="152">'
            '<rect x="0" y="0" width="630" height="152" fill="#FFFFFF"/>'
            '<text x="14" y="50" font-size="14"><tspan font-weight="700">混合标注：</tspan><tspan>同行内联无碰撞</tspan></text>'
            '<text x="14" y="92" font-size="12.0" font-weight="700">自动对账 Skill：</text>'
            '<text x="114.3" y="92" font-size="12.0">跨网银智能匹配流水与发票并输出差异清单。</text>'
            "</svg>"
        )
        gov_ok = inspect_svg_governance(clean_svg, slot_width=630, slot_height=152, min_pt=9.0)
        self.assertEqual(gov_ok["overlap_count"], 0, gov_ok["overlapping_text_pairs"])
        self.assertTrue(gov_ok["valid"], gov_ok)

        # Doctor emits DOC_SVG_TEXT_OVERLAP on colliding_svg
        with tempfile.TemporaryDirectory(prefix="htr-ov-") as td:
            root = Path(td)
            ap = root / "author.json"
            ap.write_text(json.dumps({
                "schema_version": "0.1", "project_id": "ov-test", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "unit test"},
                "sources": [], "facts": {},
                "pages": [{"id": "p1", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "多行碰字检测"},
                    {"id": "g1", "block": "custom_svg", "svg": colliding_svg},
                    {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                ]}],
            }, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
            self.assertIn("DOC_SVG_TEXT_OVERLAP", {w["code"] for w in rep["warnings"]})

    # ------------------------------------------------------------------
    # 6. Preattentive All-Highlight Guard + cycle_loop_svg Upgrade
    # ------------------------------------------------------------------
    def test_07_preattentive_highlight_saturation_and_cycle_loop_cards(self):
        with tempfile.TemporaryDirectory(prefix="htr-hi-") as td:
            root = Path(td)
            ap = root / "author.json"
            ap.write_text(json.dumps({
                "schema_version": "0.1", "project_id": "hi-test", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "unit test"},
                "sources": [], "facts": {},
                "pages": [
                    {"id": "p1-all-hi", "kind": "layout", "intent": "analysis", "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "全员高亮违规页"},
                        {"id": "k1", "block": "kpi_strip", "items": [
                            {"label": "甲", "value": "10", "highlight": True},
                            {"label": "乙", "value": "20", "highlight": True},
                            {"label": "丙", "value": "30", "highlight": True},
                        ]},
                        {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                    ]},
                    {"id": "p2-one-hi", "kind": "layout", "intent": "analysis", "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "单焦高亮合规页"},
                        {"id": "k2", "block": "kpi_strip", "items": [
                            {"label": "甲", "value": "10"},
                            {"label": "乙", "value": "20", "highlight": True},
                            {"label": "丙", "value": "30"},
                        ]},
                        {"id": "f2", "block": "source_footer", "text": "来源：测试。"},
                    ]},
                ],
            }, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
            hi_warns = [w for w in rep["warnings"] if w["code"] == "DOC_DECORATIVE_HIGHLIGHT_SATURATION"]
            self.assertEqual([w["page_id"] for w in hi_warns], ["p1-all-hi"])

        # Upgraded cycle_loop_svg: crisp #FFFFFF callout card, sharp card_radius=0, solid connector + junction dot
        colors = diagram_colors(card_radius=0)
        svg_cy, _, _ = cycle_loop_svg({
            "canvas_width": 1160,
            "center": {"title": "共创循环", "subtitle": "持续迭代"},
            "stages": [
                {"badge": "01", "title": "找痛点", "detail": "深挖业务堵点"},
                {"badge": "02", "title": "亮榜征集", "detail": "汇集一线工法"},
                {"badge": "03", "title": "合规试点", "tone": "focus", "detail": "安全区小步验证"},
                {"badge": "04", "title": "公示激励", "detail": "兑现荣誉反哺"},
            ],
        }, colors)
        root_cy = ET.fromstring(svg_cy)
        sc_rects = [el for el in root_cy.iter() if el.tag.rsplit("}", 1)[-1] == "rect" and "-sc" in (el.get("id") or "") and "-scb" not in (el.get("id") or "")]
        self.assertEqual(len(sc_rects), 4)
        for r in sc_rects:
            self.assertEqual(r.get("fill"), "#FFFFFF")
            self.assertIsNone(r.get("rx"))

    # ------------------------------------------------------------------
    # 7. Advisory Consulting Methodology Wiring & Zero Hardcoding
    # ------------------------------------------------------------------
    def test_08_advisory_methodology_wired_clean_and_zero_case_hardcoding(self):
        doc_path = SHARED / "references" / "advisory-consulting-methodology.md"
        self.assertTrue(doc_path.is_file())
        txt = doc_path.read_text(encoding="utf-8")
        for token in ("$a_1$", "$a_2$", "$a_3$", "$a_4$", "$a_5$", "report-standard.md", "Weick", "Mayer", "Halliday", "IBCS", "Tufte", "Bertin"):
            self.assertIn(token, txt)
        # Zero hardcoded brand names or private enterprise-template references
        for forbidden in ("BMW", "Mercedes", "Toyota", "Tesla", "BYD", "enterprise-templates/"):
            self.assertNotIn(forbidden, txt)
        # Wired into both how-to-report and report-audit entry points
        self.assertIn("advisory-consulting-methodology.md", (OWN / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("advisory-consulting-methodology.md", (SRC / "report-audit" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("advisory-consulting-methodology.md", (OWN / "references" / "topic-index.md").read_text(encoding="utf-8"))
        # Clean written register (zero forbidden oral, audience-addressing, or empty-slogan phrases)
        bad_voice = [
            f for f in voice_flags([ln for ln in txt.splitlines() if not ln.startswith(">")])
            if f["category"] != "coaching_narration"
        ]
        self.assertEqual(bad_voice, [])

    # ------------------------------------------------------------------
    # 8. First-Class ui.image_card & ui.image_gallery + schema Aliases & Top Errors
    # ------------------------------------------------------------------
    def test_09_first_class_image_card_gallery_and_schema_aliases(self):
        toks = _sharp_tokens()
        # 1) card_grid icon badge obeys cardRadius=0
        cg_node = lower_ui_block(UI_BLOCKS["card_grid"]["example"], tokens=toks)
        cg_str = json.dumps(cg_node, ensure_ascii=False)
        self.assertNotIn('rx=\\"8\\"', cg_str)

        # 2) image_card & image_gallery compile cleanly + exact height estimation + copy_budget anchor
        ic_spec = {"id": "ic1", "block": "image_card", "path": "demo.png", "height": 180, "fit": "contain", "caption": "官方实机界面"}
        ig_spec = {
            "id": "ig1", "block": "image_gallery", "height": 100, "fit": "cover",
            "items": [
                {"path": "demo.png", "caption": "案例一实拍"},
                {"path": "demo.png", "caption": "案例二实拍"},
                {"path": "demo.png", "caption": "案例三实拍"},
            ],
        }
        ic_est = _estimate_block_height(ic_spec, 560.0)
        ig_est = _estimate_block_height(ig_spec, 1180.0)
        self.assertIsNotNone(ic_est)
        self.assertIsNotNone(ig_est)
        self.assertGreaterEqual(ig_est, 115.0)
        self.assertLessEqual(ig_est, 160.0)

        ic_node = lower_ui_block(ic_spec, tokens=toks)
        ig_node = lower_ui_block(ig_spec, tokens=toks)
        self.assertEqual(ic_node["type"], "column")
        self.assertEqual(ig_node["type"], "grid")

        # copy_budget counts image_card & image_gallery as real visual anchors (0 text_wall)
        cb = copy_budget({"pages": [
            {"id": f"p{i}", "kind": "layout", "intent": "analysis", "blocks": [
                {"id": f"h{i}", "block": "slide_header", "title": f"实景案例页 {i}"},
                ig_spec if i % 2 == 0 else ic_spec,
                {"id": f"c{i}", "block": "callout_banner", "text": "本页结合外部官方产线实拍与一线研发软件实机界面，详细拆解跨部门业务流落地机制与量化降本提效结果，保留完整边界说明供管理层审阅核查。"},
                {"id": f"f{i}", "block": "source_footer", "text": "来源：公开资料。"},
            ]} for i in range(1, 5)
        ]})
        self.assertEqual(
            [p["page_id"] for p in cb["pages"] if any(f["category"] == "text_wall_no_visual" for f in p["visual_flags"])],
            [],
        )

        # 3) schema CLI resolves intuitive image aliases AND surfaces errors at top of JSON
        r_alias = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(ENGINE), "schema", "image,photo_grid,gallery,screenshot_frame"],
            cwd=PROJECT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(r_alias.returncode, 0, r_alias.stdout + r_alias.stderr)
        al_data = json.loads(r_alias.stdout)
        self.assertTrue(al_data["valid"])
        self.assertEqual({s["id"] for s in al_data["schemas"]}, {"ui.image_card", "ui.image_gallery"})

        r_err = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(ENGINE), "schema", "ui.image_card,ui.nonexistent_photo_widget"],
            cwd=PROJECT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(r_err.returncode, 1)
        keys_order = list(json.loads(r_err.stdout).keys())
        self.assertLess(keys_order.index("errors"), keys_order.index("schemas"))
        err0 = json.loads(r_err.stdout)["errors"][0]
        self.assertIn("ui.image_card", err0["did_you_mean"])
        self.assertIn("ui.image_gallery", err0["did_you_mean"])

        # 4) End-to-end build with ui.image_gallery stacked above ui.custom_svg
        with tempfile.TemporaryDirectory(prefix="htr-imgblk-") as td:
            root = Path(td)
            import base64
            png_bytes = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
            )
            (root / "demo.png").write_bytes(png_bytes)
            (root / "mat.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 300" width="1160" height="300">'
                '<rect x="0" y="0" width="1160" height="300" fill="#FFFFFF" stroke="#D4DEE7"/>'
                '<text x="24" y="42" font-family="Microsoft YaHei" font-size="14" fill="#111827">矩阵说明</text>'
                "</svg>",
                encoding="utf-8",
            )
            author = {
                "schema_version": "0.1", "project_id": "imgblk-e2e", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "unit test"},
                "sources": [], "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "01", "title": "真实图证一等积木端到端验证", "takeaway": "上栏三图拼版下栏直角矢量矩阵零挤压"},
                        ig_spec,
                        {"id": "m1", "block": "custom_svg", "svg_path": "mat.svg", "aspect_ratio": 3.86},
                        {"id": "f1", "block": "source_footer", "text": "来源：合成测试。"},
                    ],
                }],
            }
            (root / "author.json").write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rb = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "build", "--overwrite", "--for-audience",
                 "--geometry-policy", "computed", "--input", "author.json", "--output", "built", "--pptx", "out.pptx"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(rb.returncode, 0, rb.stdout + rb.stderr)
            self.assertTrue((root / "out.pptx").is_file())

            # 3b) Universal composite-sizing invariant: custom_svg with BOTH explicit height AND caption/heading
            # must NOT re-stamp height onto the outer wrapper column (which caused unsolvable 26.2px overflow!).
            cs_author = {
                "schema_version": "0.1", "project_id": "custom-svg-cap-h", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "unit test"},
                "sources": [], "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "01", "title": "矢量图定高加图注不溢出验证", "takeaway": "外层容器继承子叶自然总高而非硬锁同高"},
                        {"id": "s1", "block": "custom_svg", "svg_path": "mat.svg", "height": 300, "caption": "图示说明：验证外层列容器不被硬锁 300px"},
                        {"id": "f1", "block": "source_footer", "text": "来源：合成测试。"},
                    ],
                }],
            }
            (root / "cs_author.json").write_text(json.dumps(cs_author, ensure_ascii=False), encoding="utf-8")
            rcm = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "measure", "--compact", "--input", "cs_author.json"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(rcm.returncode, 0, rcm.stdout + rcm.stderr)
            self.assertTrue(json.loads(rcm.stdout)["valid"])

    def test_10_schema_envelope_notes_tokens_and_svg_overflow_delta(self):
        # 1) schema answers document envelope concepts (page, notes, brief, tokens, cardRadius) + semantic block aliases cleanly
        rs = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(ENGINE), "schema",
             "page,notes,brief,tokens.shape,cardRadius,workflow_strip,comparison_bars,stat_cards,matrix_table"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(rs.returncode, 0, rs.stdout + rs.stderr)
        payload = json.loads(rs.stdout)
        self.assertTrue(payload["valid"])
        ids = {s["id"] for s in payload["schemas"]}
        self.assertIn("author.page", ids)
        self.assertIn("author.brief", ids)
        self.assertIn("ui.step_sequence", ids)
        self.assertIn("ui.composition_bar", ids)
        self.assertIn("ui.kpi_strip", ids)
        self.assertIn("ui.evidence_table", ids)
        brief_s = next(s for s in payload["schemas"] if s["id"] == "author.brief")
        self.assertIn("cardRadius", brief_s["purpose"])
        page_s = next(s for s in payload["schemas"] if s["id"] == "author.page")
        self.assertIn("notes", page_s["optional_fields"])

        # 2) inspect_svg_governance emits exact closed-form overflow_px delta on clipped labels
        clip_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 300">'
            '<text x="640" y="120" font-size="18" fill="#000000">80%+｜四层整理后超宽测试</text>'
            '</svg>'
        )
        gov = inspect_svg_governance(clip_svg, slot_width=620, slot_height=260, card_radius=0)
        self.assertFalse(gov["valid"])
        self.assertEqual(gov["clipped_count"], 1)
        ov = gov["clipped_texts"][0].get("overflow_px") or {}
        self.assertGreater(ov.get("right", 0.0), 10.0)
        self.assertTrue(any("right+" in h for h in gov["fix_hints"]), gov["fix_hints"])

        # 3) measure --compact on a 19-page failing deck stays truly compact (<7 KB, never truncated!)
        with tempfile.TemporaryDirectory() as tmp:
            big_pages = []
            for idx in range(1, 20):
                big_pages.append({
                    "id": f"p{idx}", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": f"p{idx}-h", "block": "slide_header", "kicker": f"{idx:02d}",
                         "title": f"第 {idx} 页测试主标题用于验证长稿压缩输出体积控制",
                         "takeaway": "确认十九页同时存在文字超限与排版诊断时单行紧凑输出不截断"},
                        {"id": f"p{idx}-b", "block": "callout_banner", "label": "说明",
                         "text": "这是一段用于触发文字超限测试的长段落说明内容，用来模拟大型咨询专题报告在首次测量时多页同时超字的真实压力场景。" * 3},
                        {"id": f"p{idx}-f", "block": "source_footer", "text": "来源：压力测试。"},
                    ],
                })
            ap = Path(tmp) / "big19.json"
            ap.write_text(json.dumps({
                "schema_version": "0.1", "project_id": "big19-compact", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "test"},
                "sources": [], "facts": {}, "pages": big_pages,
            }, ensure_ascii=False), encoding="utf-8")
            rm = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "measure", "--compact", "--input", str(ap)],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertLess(len(rm.stdout), 7000, f"19-page measure --compact bloated to {len(rm.stdout)} chars")
            mdata = json.loads(rm.stdout)
            self.assertEqual(len(mdata["pages_summary"]), 19)

    # ------------------------------------------------------------------
    # 9. Parallel-Peer Color Equity & Categorical Polychrome Duality Law
    # ------------------------------------------------------------------
    def test_11_parallel_peer_color_equity_and_polychrome_duality(self):
        # 1) Pure classifier: Uniform Neutral -> PASS, Uniform Brand -> PASS, Polychrome k-hue -> PASS, Unjustified Minority -> FAIL
        self.assertTrue(classify_peer_color_equity(["#333F48", "#333F48", "#333F48"])["valid"])
        self.assertEqual(classify_peer_color_equity(["#0077C8", "#0077C8", "#0077C8", "#0077C8"])["mode"], "monochrome_uniform")
        poly = classify_peer_color_equity(["#0077C8", "#2B6E7D", "#C88A2B", "#6B5B95"])
        self.assertTrue(poly["valid"])
        self.assertEqual(poly["mode"], "polychrome_categorical")

        bias = classify_peer_color_equity(["#333F48", "#0077C8", "#333F48"])
        self.assertFalse(bias["valid"])
        self.assertEqual(bias["mode"], "minority_subset_bias")
        self.assertTrue(classify_peer_color_equity(["#333F48", "#0077C8", "#333F48"], has_semantic_asymmetry=True)["valid"])

        # 2) SVG peer card equity: catches 1-of-3 blue card, passes uniform neutral, passes polychrome 3-hue, passes red risk card
        bad_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 120">'
            '<rect x="10" y="10" width="260" height="84" fill="#FFFFFF" stroke="#CBD5E1"/>'
            '<rect x="10" y="10" width="260" height="4" fill="#333F48"/><text x="30" y="50">知识库</text>'
            '<rect x="300" y="10" width="260" height="84" fill="#F4F9FD" stroke="#0077C8"/>'
            '<rect x="300" y="10" width="260" height="4" fill="#0077C8"/><text x="320" y="50">Skill 工法</text>'
            '<rect x="590" y="10" width="260" height="84" fill="#FFFFFF" stroke="#CBD5E1"/>'
            '<rect x="590" y="10" width="260" height="4" fill="#333F48"/><text x="610" y="50">Tool 工具</text>'
            '</svg>'
        )
        self.assertEqual(len(inspect_svg_peer_color_equity(bad_svg)), 1)

        poly_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 120">'
            '<rect x="10" y="10" width="260" height="84" fill="#FFFFFF" stroke="#0077C8"/><text x="30" y="50">知识库</text>'
            '<rect x="300" y="10" width="260" height="84" fill="#FFFFFF" stroke="#2B6E7D"/><text x="320" y="50">Skill 工法</text>'
            '<rect x="590" y="10" width="260" height="84" fill="#FFFFFF" stroke="#C88A2B"/><text x="610" y="50">Tool 工具</text>'
            '</svg>'
        )
        self.assertEqual(inspect_svg_peer_color_equity(poly_svg), [])

        risk_svg = bad_svg.replace("#0077C8", "#CB333B").replace("Skill 工法", "合规红线双审")
        self.assertEqual(inspect_svg_peer_color_equity(risk_svg), [])

        # 3) Doctor end-to-end on split equal columns + custom_svg
        with tempfile.TemporaryDirectory() as tmp:
            ap = Path(tmp) / "peer_bias.json"
            ap.write_text(json.dumps({
                "schema_version": "0.1", "project_id": "peer-equity-test", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "test"},
                "sources": [], "facts": {},
                "pages": [
                    {
                        "id": "p1-biased-split", "kind": "layout", "intent": "analysis",
                        "blocks": [
                            {"id": "h1", "block": "slide_header", "title": "三件基座平权拆解", "takeaway": "三项并列要素"},
                            {"id": "sp1", "block": "split", "ratios": [33, 34, 33], "items": [
                                {"id": "c1", "type": "column", "surface": {"accent": {"kind": "rule", "color": "#333F48"}},
                                 "children": [{"id": "t1", "type": "leaf", "element": {"type": "text", "text": "知识库"}}]},
                                {"id": "c2", "type": "column", "surface": {"accent": {"kind": "rule", "color": "#0077C8"}},
                                 "children": [{"id": "t2", "type": "leaf", "element": {"type": "text", "text": "Skill 工法"}}]},
                                {"id": "c3", "type": "column", "surface": {"accent": {"kind": "rule", "color": "#333F48"}},
                                 "children": [{"id": "t3", "type": "leaf", "element": {"type": "text", "text": "Tool 工具"}}]},
                            ]},
                            {"id": "svg1", "block": "custom_svg", "svg": bad_svg, "aspect_ratio": 7.5},
                            {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                        ],
                    },
                    {
                        "id": "p2-polychrome-ok", "kind": "layout", "intent": "analysis",
                        "blocks": [
                            {"id": "h2", "block": "slide_header", "title": "多彩平权分组测试", "takeaway": "每项独立分类色即平权"},
                            {"id": "sp2", "block": "split", "ratios": [33, 34, 33], "items": [
                                {"id": "c21", "type": "column", "surface": {"accent": {"kind": "rule", "color": "#0077C8"}},
                                 "children": [{"id": "t21", "type": "leaf", "element": {"type": "text", "text": "知识库"}}]},
                                {"id": "c22", "type": "column", "surface": {"accent": {"kind": "rule", "color": "#2B6E7D"}},
                                 "children": [{"id": "t22", "type": "leaf", "element": {"type": "text", "text": "Skill 工法"}}]},
                                {"id": "c23", "type": "column", "surface": {"accent": {"kind": "rule", "color": "#C88A2B"}},
                                 "children": [{"id": "t23", "type": "leaf", "element": {"type": "text", "text": "Tool 工具"}}]},
                            ]},
                            {"id": "svg2", "block": "custom_svg", "svg": poly_svg, "aspect_ratio": 7.5},
                            {"id": "f2", "block": "source_footer", "text": "来源：测试。"},
                        ],
                    },
                ],
            }, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
            eq_warns = [w for w in rep["warnings"] if w["code"] == "DOC_UNJUSTIFIED_PEER_HIGHLIGHT"]
            self.assertEqual(len(eq_warns), 2)
            self.assertEqual({w["page_id"] for w in eq_warns}, {"p1-biased-split"})

    # ------------------------------------------------------------------
    # 12. Native Base Diagram `ui.digital_tree` (Curved Boughs + Roots + Peer Equity)
    # ------------------------------------------------------------------
    def test_12_digital_tree_base_diagram_curved_boughs_roots_and_equity(self):
        from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS, lower_ui_block
        from presentation_zero_path import inspect_svg_governance, inspect_svg_peer_color_equity

        self.assertIn("digital_tree", UI_BLOCKS)
        self.assertIn("digital_tree", DIAGRAM_BLOCKS)

        # Verify 4, 5, 6, 7, 8 branches + with/without roots + monochrome & polychrome equity
        for n_br in (4, 5, 6, 7, 8):
            branches = [
                {
                    "title": f"能力枝干 {i+1}",
                    "desc": f"聚焦业务场景 {i+1} 的提效闭环",
                    "proof": f"实证：周期压降 {15 + i * 5}%",
                }
                for i in range(n_br)
            ]
            roots = (
                [
                    {"title": "根基一 · 通用模型", "subtitle": "语言 · 视觉 · 推理"},
                    {"title": "根基二 · 工具接口", "subtitle": "标准协议 · 安全内网"},
                    {"title": "根基三 · 知识规则", "subtitle": "工法 · 制度 · 约束"},
                ]
                if n_br in (4, 6, 8)
                else []
            )
            for mode in ("monochrome", "polychrome"):
                node = lower_ui_block(
                    {
                        "id": f"dt-{n_br}-{mode}",
                        "block": "digital_tree",
                        "color_mode": mode,
                        "branches": branches,
                        "roots": roots,
                    },
                    {"shape": {"cardRadius": 0}},
                )
                self.assertEqual(node["element"]["type"], "canvas_svg")
                svg = node["element"]["svg"]
                self.assertTrue(svg.startswith("<svg"))
                # Must contain smooth curved cubic Bezier boughs (C ...)
                self.assertIn(" C ", svg)
                # Zero text overlaps, zero clipping, >=9pt min font, zero peer-color-equity violations
                gov = inspect_svg_governance(svg, slot_width=1100, slot_height=468, min_pt=9.0, card_radius=0)
                self.assertEqual(gov["overlap_count"], 0, f"overlap for n={n_br}, mode={mode}: {gov}")
                self.assertTrue(gov["valid"], f"governance failed for n={n_br}, mode={mode}: {gov}")
                self.assertEqual(inspect_svg_peer_color_equity(svg), [])

        # Verify multi-scale primary circles (varied radii) on canonical 6-branch tree
        ex_svg = lower_ui_block(UI_BLOCKS["digital_tree"]["example"])["element"]["svg"]
        root_el = ET.fromstring(ex_svg)
        primary_radii = sorted({
            round(float(el.get("r")))
            for el in root_el.iter()
            if el.tag.rsplit("}", 1)[-1] == "circle" and el.get("fill") == "#0077C8" and float(el.get("r") or 0) >= 20
        })
        self.assertGreaterEqual(len(primary_radii), 4, f"expected varied multi-scale circles, got {primary_radii}")


if __name__ == "__main__":
    unittest.main()
