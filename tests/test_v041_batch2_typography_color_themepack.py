"""Batch 2 regressions: typography, rich text, color & Theme Pack hard constraints (v0.41.0)."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

from presentation_canvas_svg import inspect_canvas_svg, lower_canvas_svg  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import _audit_body_color_abuse, page_copy  # noqa: E402
from presentation_data_links import DataLinkError, refresh_document_links  # noqa: E402
from presentation_document import resolve_text, resolve_value  # noqa: E402
from presentation_executive_templates import _pal, compile_executive_template_block  # noqa: E402
from presentation_svg import SceneRenderer  # noqa: E402
from presentation_theme_pack import (  # noqa: E402
    SCHEMA as THEME_PACK_SCHEMA,
    _apply_confidentiality_level,
    apply_theme_pack,
)
from presentation_typography import resolve_text_style  # noqa: E402
from presentation_ui_blocks import expand_ui_blocks_in_page  # noqa: E402
from presentation_ui_diagrams import diagram_colors, interval_timeline_svg  # noqa: E402
from presentation_ui_styles import apply_svg_surface_skin  # noqa: E402
from report_ppt import TemplateInputError, load_template  # noqa: E402


def _custom_tokens():
    tokens = copy.deepcopy(load_template()[2])
    tokens["font"]["families"]["body"] = "CorporateSansCN"
    tokens["font"]["families"]["title"] = "CorporateSansTitle"
    tokens["font"]["families"]["latin"] = "CorporateLatin"
    roles = tokens["color"].setdefault("palette", {"id": "custom", "roles": {}})["roles"]
    roles["primary"] = "#123456"
    roles["secondary"] = "#0A66C2"
    roles["accentSurface"] = "#EEF4FA"
    roles["border"] = "#B8C7D9"
    return tokens


def _extract_svg_strings(node):
    if isinstance(node, dict):
        if isinstance(node.get("svg"), str):
            yield node["svg"]
        for v in node.values():
            yield from _extract_svg_strings(v)
    elif isinstance(node, list):
        for it in node:
            yield from _extract_svg_strings(it)


class Batch2TypographyColorThemePackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_tokens = load_template()[2]

    def test_latin_font_family_propagated_and_canvas_svg_inherits_token_font(self):
        tokens = _custom_tokens()
        style = resolve_text_style(tokens, "body")
        self.assertEqual(style["font_family"], "CorporateSansCN")
        self.assertEqual(style["latin_font_family"], "CorporateLatin")

        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 80"><text x="10" y="40" font-size="16">Hello 世界</text></svg>'
        info = inspect_canvas_svg({"id": "c1", "svg": svg}, tokens=tokens)
        self.assertIn(b"CorporateSansCN", info["raw"])
        elem, _, _ = lower_canvas_svg(
            {"id": "c1", "type": "canvas_svg", "svg": svg},
            [0, 0, 200, 80],
            tokens,
        )
        txt = next(n for n in elem.iter() if n.tag.endswith("text"))
        self.assertEqual(txt.get("font-family"), "CorporateSansCN")

    def test_executive_templates_and_diagrams_honor_palette_and_font(self):
        tokens = _custom_tokens()
        pal = _pal(tokens)
        self.assertEqual(pal["dark"], "#123456")
        self.assertEqual(pal["header"], "#123456")
        self.assertEqual(pal["accent"], "#0A66C2")
        self.assertEqual(pal["surface"], "#EEF4FA")
        self.assertEqual(pal["border"], "#B8C7D9")
        self.assertEqual(pal["font"], "CorporateSansCN")

        dcols = diagram_colors(
            dark="#123456", accent="#0A66C2", ink="#101820", muted="#4A5568",
            rule="#CBD5E1", surface="#EEF4FA", font="CorporateSansCN",
        )
        markup, _, _ = interval_timeline_svg(
            {"events": [{"label": "2024", "action": "启动"}, {"label": "2025", "action": "推进"}], "spacing": "equal"},
            dcols,
        )
        self.assertIn('font-family="CorporateSansCN"', markup)

    def test_dark_header_body_no_black_on_black_contrast(self):
        tokens = copy.deepcopy(self.base_tokens)
        # 1) executive_templates: design.split/asymmetric-1-plus-3 with dark_header_body
        node = compile_executive_template_block(
            "t1",
            "design.split/asymmetric-1-plus-3",
            {
                "card_style": "dark_header_body",
                "anchor": {"headline": "核心判断", "metric": "92%"},
                "items": [
                    {"title": "支柱一", "detail": "核心内容一", "tone": "accent"},
                    {"title": "支柱二", "detail": "核心内容二", "tone": "neutral"},
                    {"title": "支柱三", "detail": "核心内容三", "tone": "neutral"},
                ],
            },
            tokens,
        )
        svgs = list(_extract_svg_strings(node))
        self.assertTrue(svgs)
        # Non-focal cards ("支柱二", "支柱三") must have white title fill (#FFFFFF) on the dark header band
        self.assertIn('fill="#FFFFFF">支柱二<', svgs[0])
        self.assertIn('fill="#FFFFFF">支柱三<', svgs[0])

        # 2) presentation_ui_v037_batch: option_cards with dark_header_body
        opt, _ = expand_ui_blocks_in_page(
            {
                "id": "p-opt",
                "kind": "layout",
                "blocks": [
                    {
                        "id": "opt1",
                        "block": "option_cards",
                        "card_style": "dark_header_body",
                        "options": [
                            {"title": "方案A", "summary": "维持原路径"},
                            {"title": "方案B", "summary": "加速方案", "recommended": True},
                        ],
                    }
                ],
            },
            tokens=tokens,
        )
        opt_svgs = list(_extract_svg_strings(opt))
        self.assertTrue(opt_svgs)
        self.assertIn('fill="#FFFFFF">方案A<', opt_svgs[0])

    def test_highlight_col_uses_soft_fill_not_hardcoded_blue(self):
        tbl_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 200">'
            '<rect x="10" y="10" width="180" height="40" fill="#FFFFFF"/>'
            '<rect x="200" y="10" width="180" height="40" fill="#FFFFFF"/>'
            '<rect x="10" y="60" width="180" height="40" fill="#FFFFFF"/>'
            '<rect x="200" y="60" width="180" height="40" fill="#FFFFFF"/>'
            '</svg>'
        )
        out = apply_svg_surface_skin(
            tbl_svg, family="table", skin_name="highlight_col",
            accent_hex="#123456", dark_hex="#123456", border_hex="#B8C7D9", soft_fill="#EEF4FA",
        )
        self.assertIn("#EEF4FA", out)
        self.assertNotIn("#EAF3FB", out)

    def test_text_profile_enforces_9pt_even_without_design_profile(self):
        with tempfile.TemporaryDirectory() as td:
            doc = {
                "schema_version": "0.1",
                "project_id": "no-dp",
                "revision": 1,
                "brief": {"audience": "exec"},  # intentionally omits design_profile
                "sources": [],
                "facts": {},
                "pages": [
                    {
                        "id": "p1",
                        "kind": "layout",
                        "layout_version": "0.1",
                        "job": "font floor check",
                        "layout": {
                            "id": "root",
                            "type": "column",
                            "children": [
                                {
                                    "id": "tiny",
                                    "type": "leaf",
                                    "element": {"type": "text", "text": "过小字号", "style": {"font_size": 8}},
                                }
                            ],
                        },
                    }
                ],
            }
            with self.assertRaisesRegex(TemplateInputError, "minimum is 9pt"):
                build_project(doc, Path(td) / "out", geometry_policy="computed")

    def test_body_color_abuse_catches_page_blocks(self):
        bad_page = {
            "id": "p1",
            "kind": "layout",
            "blocks": [
                {"id": "h", "block": "slide_header", "title": "示例页", "takeaway": "整段导语被错误标成高亮蓝色导致重点失效" * 2, "takeaway_color": "secondary"},
                {
                    "id": "b",
                    "block": "callout_banner",
                    "label": "正文",
                    "color": "#0077C8",
                    "text": "这是一整段用亮蓝色书写的普通正文段落内容，用来验证块级正文色滥用检测能生效并且触发警报。",
                },
            ],
        }
        acc, tot = _audit_body_color_abuse(bad_page)
        self.assertGreaterEqual(tot, 60)
        self.assertGreaterEqual(acc / tot, 0.35)
        rep = page_copy(bad_page)
        cats = {f["category"] for f in rep["visual_flags"]}
        self.assertIn("accent_color_body_abuse", cats)

    def test_theme_pack_confidentiality_boxes_and_font_size_guardrails(self):
        bar = "□ C0-Public  ☒ C1-Internal  □ C2-Confidential"
        updated = _apply_confidentiality_level(bar, "C2")
        self.assertIn("☐ C1-Internal", updated)
        self.assertIn("☑ C2-Confidential", updated)

        tokens = copy.deepcopy(self.base_tokens)
        tokens["font"]["sizes"]["body"] = 14.0
        tokens["font"]["sizes"]["caption"] = 9.0
        pack = {
            "schema": THEME_PACK_SCHEMA,
            "id": "corp-test",
            "label": "Corp Test",
            "theme_slots": copy.deepcopy(tokens["theme"]["slots"]),
            "fonts": {"title": "CorpTitle", "body": "CorpBody", "latin": "CorpLatin"},
            "role_backgrounds": {"content": {"kind": "solid", "color": "#FFFFFF"}},
            "chrome": {"confidentiality_bar": bar},
        }
        applied = apply_theme_pack(tokens, pack, confidentiality_level="C2")
        self.assertGreaterEqual(applied["font"]["sizes"]["body"], 18.67)
        self.assertGreaterEqual(applied["font"]["sizes"]["caption"], 12.0)
        self.assertIn("☑ C2-Confidential", applied["theme_pack"]["chrome"]["confidentiality_bar"])

    def test_draft_init_with_theme_pack_omits_hardcoded_padding(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "starter.json"
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "report_engine.py"), "draft", "--init", "--theme-pack", "corp-x", "--output", str(out)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertNotIn("padding", doc["pages"][0])
            self.assertEqual(doc["brief"]["theme_pack"], "corp-x")

    def test_theme_pack_and_data_links_block_path_traversal_and_support_leading_slash_xlsx(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            secret = root / "secret.png"
            secret.write_bytes(b"SECRET")
            pack_dir = root / "pack"
            pack_dir.mkdir()
            tokens = copy.deepcopy(self.base_tokens)
            tokens["theme_pack"] = {
                "schema": THEME_PACK_SCHEMA,
                "id": "evil-pack",
                "pack_dir": str(pack_dir),
                "role_backgrounds": {"content": {"kind": "image", "path": "../secret.png"}},
                "chrome": {},
            }
            page = {"id": "p1", "kind": "scene", "elements": []}
            renderer = SceneRenderer(page, tokens, None, resolve_text, resolve_value, {})
            with self.assertRaises(TemplateInputError):
                renderer.render()

            # data_links blocks traversal & absolute paths
            outside = root / "outside.csv"
            outside.write_text("k,v\na,1\n", encoding="utf-8")
            work = root / "work"
            work.mkdir()
            doc_trav = {
                "facts": {"a": {"value": 0}},
                "data_links": [{"kind": "fact_cell", "source": "../outside.csv", "cell": "B2", "fact": "a"}],
            }
            with self.assertRaises(DataLinkError):
                refresh_document_links(doc_trav, work)

            # data_links handles standard .xlsx Target="/xl/worksheets/sheet1.xml" without xl/xl/ crash
            xlsx_path = work / "std.xlsx"
            with ZipFile(xlsx_path, "w") as zf:
                zf.writestr(
                    "xl/workbook.xml",
                    '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                    '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
                )
                zf.writestr(
                    "xl/_rels/workbook.xml.rels",
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                    'Target="/xl/worksheets/sheet1.xml"/></Relationships>',
                )
                zf.writestr(
                    "xl/worksheets/sheet1.xml",
                    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                    '<sheetData><row r="1"><c r="A1"><v>42</v></c></row></sheetData></worksheet>',
                )
            doc_ok = {
                "facts": {"metric": {"value": 0}},
                "data_links": [{"kind": "fact_cell", "source": "std.xlsx", "sheet": "Sheet1", "cell": "A1", "fact": "metric"}],
            }
            updated, receipt = refresh_document_links(doc_ok, work)
            self.assertEqual(updated["facts"]["metric"]["value"], 42)
            self.assertEqual(receipt["changed_count"], 1)


if __name__ == "__main__":
    unittest.main()
