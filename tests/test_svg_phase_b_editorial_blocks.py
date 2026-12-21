"""Phase B Tests: Editorial SVG Layout Blocks, aspect_ratio='auto', WCAG Scrim & SSOT (75/168)."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (str(HTR_SCRIPTS), str(SHARED_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import ppt_runtime
import presentation_compiler as pcomp
import presentation_content_diagnostics as pdiag
import presentation_copy_budget as pcb
import presentation_layout as playout
import presentation_ui_blocks as pub
import presentation_visual_fields as pvf
import report_ppt as rppt


ART_GRADIENT_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 480">
  <defs>
    <linearGradient id="bgGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0B192C"/>
      <stop offset="55%" stop-color="#1E3A5F"/>
      <stop offset="100%" stop-color="#0077C8"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="#0077C8" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="640" height="480" fill="url(#bgGrad)"/>
  <circle cx="380" cy="220" r="170" fill="url(#glow)"/>
  <circle cx="380" cy="220" r="78" fill="#FFFFFF" opacity="0.92"/>
  <path d="M 110 340 C 210 220 330 390 540 160" fill="none" stroke="#7DD3FC" stroke-width="6" stroke-linecap="round"/>
</svg>"""

SPOT_SVG_A = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 140">
  <defs><linearGradient id="sa" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#E0F2FE"/><stop offset="100%" stop-color="#0077C8"/></linearGradient></defs>
  <rect x="28" y="20" width="184" height="100" rx="18" fill="url(#sa)" opacity="0.28"/>
  <circle cx="120" cy="70" r="34" fill="#0077C8"/>
  <circle cx="120" cy="70" r="14" fill="#FFFFFF"/>
</svg>"""

SPOT_SVG_B = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 140">
  <rect x="44" y="24" width="152" height="92" rx="14" fill="#333F48" opacity="0.14"/>
  <rect x="72" y="42" width="96" height="56" rx="10" fill="#333F48"/>
  <circle cx="152" cy="70" r="12" fill="#38BDF8"/>
</svg>"""


def _build_pptx_from_doc(doc: dict, tmp_dir: Path) -> tuple[dict, Path]:
    out_dir = tmp_dir / "built"
    pptx_path = tmp_dir / "out.pptx"
    pcomp.build_project(doc, out_dir, geometry_policy="computed")
    chk = ppt_runtime.check_project(out_dir, out_dir / "tokens.json")
    if chk.get("status") != "pass":
        raise AssertionError(f"check_project failed: {chk}")
    exp = ppt_runtime.export_project(out_dir, pptx_path, out_dir / "tokens.json")
    if exp.get("status") != "pass":
        raise AssertionError(f"export_project failed: {exp}")
    diag = pcomp.read_json(out_dir / "content-diagnostics.json")
    return diag, pptx_path


class SVGPhaseBEditorialBlocksTests(unittest.TestCase):
    def test_01_layout_aspect_ratio_auto_and_surface_rx_opacity(self):
        _, _, tokens = rppt.load_template(rppt.DEFAULT_TEMPLATE)
        page = {
            "id": "p-auto",
            "kind": "layout",
            "layout_version": "0.1",
            "intent": "architecture",
            "layout": {
                "id": "root",
                "type": "column",
                "padding": [50, 40, 50, 40],
                "gap": 16,
                "children": [
                    {
                        "id": "card",
                        "type": "column",
                        "padding": [16, 12, 16, 12],
                        "surface": {"fill": "#FFFFFF", "stroke": "#CBD5E1", "shape": "roundRect", "rx": 12, "opacity": 0.9},
                        "children": [
                            {
                                "id": "art",
                                "type": "leaf",
                                "width": 400,
                                "aspect_ratio": "auto",
                                "element": {
                                    "type": "canvas_svg",
                                    "role": "illustration",
                                    "svg": ART_GRADIENT_SVG,
                                    "fallback": "allow",
                                    "alt": "gradient art",
                                },
                            }
                        ],
                    }
                ],
            },
        }
        scene, report = playout.lower_layout_page(page, {}, (1280, 720), tokens)
        art_node = next(n for n in report["nodes"] if n["id"] == "art")
        # viewBox is 640x480 -> ratio 4:3 -> at width 400 height must be 300!
        self.assertAlmostEqual(art_node["frame"][2], 400.0, places=2)
        self.assertAlmostEqual(art_node["frame"][3], 300.0, places=2)
        surf_el = next(el for el in scene["elements"] if el["id"] == "card--surface")
        self.assertEqual(surf_el["rx"], 12)
        self.assertAlmostEqual(surf_el["opacity"], 0.9, places=3)

        # aspect_ratio="auto" on non-canvas_svg leaf must still be rejected!
        bad_page = json.loads(json.dumps(page))
        bad_page["layout"]["children"][0]["children"][0]["element"] = {"type": "shape", "shape": "rect", "fill": "#EEEEEE"}
        with self.assertRaises(playout.LayoutError):
            playout.validate_layout_page(bad_page)

    def test_02_wcag_scrim_contrast_auto_guard(self):
        # Dangerously low opacity 0.25 over arbitrary art must fail raw worst-case and get lifted >= 4.5:1
        raw_c = pdiag.worst_case_scrim_contrast("#14212B", "#FFFFFF", 0.25)
        self.assertLess(raw_c, 4.5)
        safe_op = pdiag.ensure_safe_scrim_opacity("#14212B", "#FFFFFF", 0.25, min_contrast=4.5)
        self.assertGreater(safe_op, 0.50)
        self.assertGreaterEqual(pdiag.worst_case_scrim_contrast("#14212B", "#FFFFFF", safe_op), 4.5)

        # Dark scrim + white text also meets >= 4.5:1
        safe_dark = pdiag.ensure_safe_scrim_opacity("#FFFFFF", "#0F172A", 0.30, min_contrast=4.5)
        self.assertGreaterEqual(pdiag.worst_case_scrim_contrast("#FFFFFF", "#0F172A", safe_dark), 4.5)

    def test_03_all_four_editorial_blocks_compile_and_export_dual_stream_pptx(self):
        doc = {
            "schema_version": "0.1",
            "project_id": "svg-phase-b-showcase",
            "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1-hero",
                    "intent": "cover",
                    "blocks": [
                        {
                            "id": "hero",
                            "block": "hero_backdrop",
                            "height": 620,
                            "scrim_side": "left",
                            "scrim_tone": "dark",
                            "scrim_opacity": 0.35,  # Intentionally low -> engine must auto-lift for WCAG AA!
                            "eyebrow": "2027 架构升级",
                            "headline": "双流矢量原画与确定性排版融合",
                            "subtitle": "结构图原生可编辑，概念原画走双流无损 svgBlip 内嵌",
                            "metrics": [{"value": "75", "label": "活跃积木"}, {"value": "2048px", "label": "高分回退"}],
                            "takeaway": "全页文本与对比度由引擎自动保障",
                            "svg": ART_GRADIENT_SVG,
                        }
                    ],
                },
                {
                    "id": "p2-split",
                    "intent": "architecture",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "kicker": "01 双栏原画", "title": "杂志级图文并置", "takeaway": "右栏概念原画配圆角满幅裁切，左栏论点由引擎精确测高"},
                        {
                            "id": "es",
                            "block": "editorial_split",
                            "side": "right",
                            "ratio": "52:48",
                            "eyebrow": "核心机制",
                            "items": [
                                {"badge": "01", "title": "矢量原生与无损双轨", "metric": "双轨", "detail": "图元框图转原生形状组，高阶原画无损内嵌", "tone": "focus"},
                                {"badge": "02", "title": "版面几何全自动重排", "detail": "杜绝文字溢出与比例变形"},
                            ],
                            "takeaway": "视觉表现力与工程确定性兼得",
                            "svg": ART_GRADIENT_SVG,
                        },
                        {"id": "f2", "block": "source_footer", "text": "来源：HTR Phase B 架构验证套件"},
                    ],
                },
                {
                    "id": "p3-annot",
                    "intent": "architecture",
                    "blocks": [
                        {"id": "h3", "block": "slide_header", "kicker": "02 引线批注", "title": "无字原画配引擎精确引线", "takeaway": "AI 专注绘制干净视觉隐喻，批注卡按纵坐标自动排序零交叉"},
                        {
                            "id": "ai",
                            "block": "annotated_illustration",
                            "layout_mode": "both",
                            "svg": ART_GRADIENT_SVG,
                            "callouts": [
                                {"label": "底层渐变背景", "detail": "保留双流无损平滑色阶", "anchor": [0.22, 0.72], "side": "left"},
                                {"label": "输入光轨入口", "detail": "顺滑三次贝塞尔视线引导", "anchor": [0.25, 0.28], "side": "left"},
                                {"label": "核心聚焦靶心", "detail": "主视觉锚点与光晕层次", "anchor": [0.59, 0.46], "side": "right", "tone": "focus"},
                                {"label": "右侧输出端点", "detail": "收敛至最终业务结论", "anchor": [0.84, 0.34], "side": "right"},
                            ],
                        },
                        {"id": "f3", "block": "source_footer", "text": "来源：HTR Phase B 架构验证套件"},
                    ],
                },
                {
                    "id": "p4-spots",
                    "intent": "summary",
                    "blocks": [
                        {"id": "h4", "block": "slide_header", "kicker": "03 概念微插画", "title": "三大核心价值支柱", "takeaway": "等高图槽承载风格统一微插画，取代单调纯文字三列卡"},
                        {
                            "id": "sg",
                            "block": "spot_card_grid",
                            "cards": [
                                {"badge": "支柱一", "metric": "原生渐变", "title": "结构图可编辑", "detail": "线性与径向渐变直转原生形状填充", "tone": "focus", "svg": SPOT_SVG_A},
                                {"badge": "支柱二", "metric": "svgBlip", "title": "原画无损缩放", "detail": "完整保留滤镜、裁切与透明度", "svg": SPOT_SVG_B},
                                {"badge": "支柱三", "metric": "WCAG AA", "title": "文字高对比保障", "detail": "引擎自动测字换行并守护留白", "svg": SPOT_SVG_A},
                            ],
                        },
                        {"id": "f4", "block": "source_footer", "text": "来源：HTR Phase B 架构验证套件"},
                    ],
                },
            ],
        }

        with tempfile.TemporaryDirectory() as td:
            receipt, pptx_path = _build_pptx_from_doc(doc, Path(td))
            self.assertTrue(pptx_path.is_file())
            self.assertEqual(len(receipt["pages"]), 4)

            # Verify hero_backdrop auto-lifted scrim opacity to guarantee WCAG AA >= 4.5:1
            expanded_doc, _ = pub.expand_ui_blocks_in_document(doc)
            hero_node = expanded_doc["pages"][0]["layout"]["children"][0]
            self.assertGreaterEqual(hero_node["metadata"]["wcag_sub_contrast"], 4.5)
            self.assertGreater(hero_node["metadata"]["effective_scrim_opacity"], 0.65)

            # Verify copy_budget recognizes all 4 editorial blocks as primary visuals & ignores raw SVG XML tags!
            budget = pcb.copy_budget(doc)
            self.assertEqual(len(budget["pages"]), 4)
            self.assertEqual(budget.get("text_wall_pages") or [], [])
            for pg_b in budget["pages"]:
                # Raw <svg> XML tags must NEVER inflate visible_chars
                self.assertLess(pg_b["visible_chars"], 180, f"{pg_b['page_id']} visible_chars bloated: {pg_b['visible_chars']}")

            # Verify PPTX package embeds genuine dual-stream svgBlip + PNG fallback media AND native text
            with zipfile.ZipFile(pptx_path, "r") as zf:
                names = zf.namelist()
                svgs = [n for n in names if n.startswith("ppt/media/") and n.endswith(".svg")]
                pngs = [n for n in names if n.startswith("ppt/media/") and n.endswith(".png")]
                self.assertGreaterEqual(len(svgs), 1, "Expected embedded lossless SVG media")
                self.assertGreaterEqual(len(pngs), 1, "Expected paired HiDPI PNG fallback media")
                slide1_xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
                self.assertIn("svgBlip", slide1_xml)
                self.assertIn("双流矢量原画与确定性排版融合", slide1_xml)
                slide3_xml = zf.read("ppt/slides/slide3.xml").decode("utf-8")
                self.assertIn("核心聚焦靶心", slide3_xml)
                self.assertIn("svgBlip", slide3_xml)

    def test_04_ssot_75_blocks_visual_fields_and_discover_examples(self):
        self.assertGreaterEqual(len(pub.UI_BLOCKS), 76)
        bmap = pvf.build_block_visual_intents()
        self.assertEqual(len(bmap), len(pub.UI_BLOCKS))
        for bid in ("editorial_split", "annotated_illustration", "hero_backdrop", "spot_card_grid"):
            self.assertIn(bid, pub.UI_BLOCKS)
            self.assertIn(bid, pub.BLOCK_SEMANTICS)
            self.assertIn(bid, pub.ELASTIC_VARIANTS)
            self.assertIn(bid, bmap)
            self.assertIn(bid, pcb.VISUAL_TOPOLOGY_BLOCKS)
            # Ensure every registered example compiles cleanly via lower_ui_block!
            ex = pub.UI_BLOCKS[bid]["example"]
            lowered = pub.lower_ui_block(ex)
            self.assertIn("type", lowered)


if __name__ == "__main__":
    unittest.main()
