"""v0.32 Regression Suite: Main/Backup triage, tiered decision_ask, and enterprise template library."""
from __future__ import annotations

import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
import zlib

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "skill-src" / "shared" / "scripts"
for _p in (str(SCRIPTS), str(SHARED_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_checklist  # noqa: E402
import ppt_runtime  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_library import profile_identity  # noqa: E402
from presentation_storyline_bridge import audit_storyline, compile_storyline_to_author  # noqa: E402
from presentation_theme_pack import (  # noqa: E402
    ENTERPRISE_TEMPLATES_DIR,
    extract_theme_pack,
    list_enterprise_templates,
    resolve_enterprise_template,
)
from presentation_ui_diagrams import diagram_colors  # noqa: E402
from presentation_ui_topologies import decision_ask_svg  # noqa: E402


def _png_bytes(width: int, height: int, rgba: tuple[int, int, int, int]) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    row = b"\x00" + bytes(rgba) * width
    idat = zlib.compress(row * height)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _make_three_slide_enterprise_pptx(path: Path) -> None:
    """Synthetic 3-slide (Cover / Content / Closing) corporate PPTX with full-bleed <p:pic> bgs,
    charcoal accent1 + blue accent2, 40%-alpha watermark master, per-role logos, and bottom-left blue confidentiality bar."""
    bg_cover = _png_bytes(160, 90, (230, 240, 248, 255))
    bg_content = _png_bytes(160, 90, (220, 232, 244, 255))
    logo_png = _png_bytes(90, 30, (0, 119, 200, 255))

    theme_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="DemoCorp 16x9">
  <a:themeElements>
    <a:clrScheme name="DemoCorp">
      <a:dk1><a:srgbClr val="000000"/></a:dk1>
      <a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="A7A7A7"/></a:dk2>
      <a:lt2><a:srgbClr val="535353"/></a:lt2>
      <a:accent1><a:srgbClr val="333F48"/></a:accent1>
      <a:accent2><a:srgbClr val="0077C8"/></a:accent2>
      <a:accent3><a:srgbClr val="A6BBC8"/></a:accent3>
      <a:accent4><a:srgbClr val="FFC72C"/></a:accent4>
      <a:accent5><a:srgbClr val="CB333B"/></a:accent5>
      <a:accent6><a:srgbClr val="84BD00"/></a:accent6>
      <a:hlink><a:srgbClr val="0077C8"/></a:hlink>
      <a:folHlink><a:srgbClr val="A6BBC8"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="DemoCorp Fonts">
      <a:majorFont><a:latin typeface="Arial"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface="Arial"/></a:majorFont>
      <a:minorFont><a:latin typeface="Arial"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface="Arial"/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="DemoCorp"><a:fillStyleLst/><a:lnStyleLst/><a:effectStyleLst/><a:bgFillStyleLst/></a:fmtScheme>
  </a:themeElements>
</a:theme>"""

    pres_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <p:sldIdLst>
    <p:sldId id="256" r:id="rId1"/>
    <p:sldId id="257" r:id="rId2"/>
    <p:sldId id="258" r:id="rId3"/>
  </p:sldIdLst>
  <p:sldSz cx="12192000" cy="6858000"/>
</p:presentation>"""

    pres_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide3.xml"/>
</Relationships>"""

    master_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout2.xml"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout3.xml"/>
  <Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/bg_content.png"/>
  <Relationship Id="rId6" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/logo.png"/>
</Relationships>"""

    master_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <p:cSld>
    <p:spTree>
      <p:pic>
        <p:nvPicPr><p:cNvPr id="2" name="WatermarkBg"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId5"><a:alphaModFix amt="40000"/></a:blip></p:blipFill>
        <p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="6858000"/></a:xfrm></p:spPr>
      </p:pic>
      <p:pic>
        <p:nvPicPr><p:cNvPr id="3" name="HeaderLogo"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId6"/></p:blipFill>
        <p:spPr><a:xfrm><a:off x="10896000" y="261000"/><a:ext cx="808000" cy="252000"/></a:xfrm></p:spPr>
      </p:pic>
      <p:sp>
        <p:nvSpPr><p:cNvPr id="4" name="ConfBar"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
        <p:spPr><a:xfrm><a:off x="504000" y="6430000"/><a:ext cx="4800000" cy="210000"/></a:xfrm></p:spPr>
        <p:txBody><a:bodyPr/><a:p><a:r><a:rPr><a:solidFill><a:schemeClr val="accent2"/></a:solidFill></a:rPr><a:t>保密级别  ☐ C3-Secret  ☐ C2-Confidential  ☐ C1-Internal  ☐ C0-Public</a:t></a:r></a:p></p:txBody>
      </p:sp>
    </p:spTree>
  </p:cSld>
</p:sldMaster>"""

    # Cover layout: full-bleed cover image + top-right logo
    layout1_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/bg_cover.png"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/logo.png"/>
</Relationships>"""
    layout1_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" showMasterSp="0" type="title">
  <p:cSld name="1_标题幻灯片">
    <p:spTree>
      <p:pic>
        <p:nvPicPr><p:cNvPr id="2" name="CoverBg"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId1"/></p:blipFill>
        <p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="6858000"/></a:xfrm></p:spPr>
      </p:pic>
      <p:pic>
        <p:nvPicPr><p:cNvPr id="3" name="CoverLogo"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId2"/></p:blipFill>
        <p:spPr><a:xfrm><a:off x="10896000" y="261000"/><a:ext cx="808000" cy="252000"/></a:xfrm></p:spPr>
      </p:pic>
    </p:spTree>
  </p:cSld>
</p:sldLayout>"""

    # Content layout: inherits master watermark + top-right logo + bottom-left confidentiality bar
    layout2_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" type="obj">
  <p:cSld name="标题和内容"><p:spTree/></p:cSld>
</p:sldLayout>"""

    # Closing layout: full-bleed closing bg + centered large logo
    layout3_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/bg_content.png"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/logo.png"/>
</Relationships>"""
    layout3_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" showMasterSp="0" type="blank">
  <p:cSld name="空白">
    <p:spTree>
      <p:pic>
        <p:nvPicPr><p:cNvPr id="2" name="ClosingBg"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId1"/></p:blipFill>
        <p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="6858000"/></a:xfrm></p:spPr>
      </p:pic>
      <p:pic>
        <p:nvPicPr><p:cNvPr id="3" name="ClosingLogo"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId2"/></p:blipFill>
        <p:spPr><a:xfrm><a:off x="4472000" y="2922000"/><a:ext cx="3248000" cy="1013000"/></a:xfrm></p:spPr>
      </p:pic>
    </p:spTree>
  </p:cSld>
</p:sldLayout>"""

    blank_slide = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree/></p:cSld></p:sld>"""

    def _srel(n: int) -> str:
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout{n}.xml"/>'
            "</Relationships>"
        )

    with ZipFile(path, "w") as zf:
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", layout1_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout1_rels)
        zf.writestr("ppt/slideLayouts/slideLayout2.xml", layout2_xml)
        zf.writestr("ppt/slideLayouts/slideLayout3.xml", layout3_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout3.xml.rels", layout3_rels)
        for i in (1, 2, 3):
            zf.writestr(f"ppt/slides/slide{i}.xml", blank_slide)
            zf.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", _srel(i))
        zf.writestr("ppt/media/bg_cover.png", bg_cover)
        zf.writestr("ppt/media/bg_content.png", bg_content)
        zf.writestr("ppt/media/logo.png", logo_png)


class TestV032BackupTieredDecisionAndEnterpriseTemplates(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_main_vs_backup_triage_audit_and_compilation(self):
        storyline = {
            "project_id": "v032-triage",
            "audience": "管理层",
            "decision_goal": "今日拍板流程接入方案与资源授权",
            "deck_kind": "decision",
            "pages": [
                {"id": "p1-cover", "role": "cover", "title": "跨主体降本协同方案", "kicker": "专项决策汇报", "date": "2026-12-08"},
                {
                    "id": "p2-glossary",
                    "role": "argument",
                    "section": "main",
                    "kicker": "背景定义",
                    "title": "四主体与三概念边界",
                    "claim": "先界定四类主体与三类会议的职责边界以统一术语",
                    "logic_relation": "主体定义与概念边界对照",
                    "source": "访谈纪要",
                },
                {
                    "id": "p3-debate",
                    "role": "debate",
                    "kicker": "方案辩论",
                    "title": "存量保留与增量叠加",
                    "claim": "不动旧审批主链仅叠加纪要沉淀与外部接入，风险可控",
                    "counter_argument": "反方质疑重构更彻底，但会冲击既定审批节拍",
                    "logic_relation": "As-Is vs To-Be 对比论证",
                    "visual_hint": "as_is_to_be",
                    "source": "方案评估",
                },
                {
                    "id": "p4-decision",
                    "role": "decision",
                    "kicker": "提请决策",
                    "title": "今日分级拍板与资源授权",
                    "claim": "首定主体决策权归属，配套授权模板设计与跨部接口，截止本周五",
                    "logic_relation": "四要件决策拍板与资源协调",
                    "visual_hint": "decision_ask",
                    "source": "本场审议口径",
                },
            ],
        }
        # 1. Expository concept-boundary page placed in Main triggers warning
        audit_before = audit_storyline(storyline)
        self.assertTrue(audit_before["valid"])
        codes_before = {w["code"] for w in audit_before["warnings"]}
        self.assertIn("expository_page_in_main_consider_backup", codes_before)
        self.assertEqual(audit_before["main_page_count"], 3)
        self.assertEqual(audit_before["backup_page_count"], 0)

        # 2. Moving it to section='backup' clears the warning; 1-page backup omits redundant divider unless backup_divider=True
        storyline["pages"][1]["section"] = "backup"
        storyline["backup_divider"] = True
        storyline["pages"].append({"id": "p5-closing", "role": "ending", "brand_closing": True, "title": "项目组", "date": "2026-12-08"})
        audit_after = audit_storyline(storyline)
        codes_after = {w["code"] for w in audit_after["warnings"]}
        self.assertNotIn("expository_page_in_main_consider_backup", codes_after)
        self.assertEqual(audit_after["main_page_count"], 2)
        self.assertEqual(audit_after["backup_page_count"], 1)

        author, report = compile_storyline_to_author(storyline)
        ids = [p["id"] for p in author["pages"]]
        self.assertEqual(ids, ["p1-cover", "p3-debate", "p4-decision", "backup-divider", "p2-glossary", "p5-closing"])
        backup_page = author["pages"][4]
        self.assertEqual(backup_page["section"], "backup")
        self.assertEqual(backup_page["page_role"], "backup")
        self.assertTrue(backup_page["blocks"][0]["kicker"].startswith("BACKUP · "))
        self.assertEqual(author["pages"][3]["page_role"], "divider")
        self.assertEqual(author["pages"][5]["page_role"], "closing")

        budget = copy_budget(author)
        self.assertEqual(budget["backup_page_count"], 2)  # backup-divider + p2-glossary
        self.assertEqual(budget["main_page_count"], 4)

    def test_decision_ask_tiered_default_and_legacy_table_warning(self):
        colors = diagram_colors()
        spec = {
            "decisions": [
                {
                    "priority": "P0",
                    "category": "首要拍板",
                    "topic": "新主体内部审批机制与职责边界",
                    "options": ["A：双线并行共用内部评审", "B：新主体独立建立审批链"],
                    "recommendation": "建议 A：复用既有专业评估并保持数据隔离",
                    "resource": "需指定 1 名跨主体流程接口人",
                    "impact": "阻塞开发启动与数据权限边界冻结，全盘顺延 3 周",
                    "owner": "管理层",
                    "deadline": "开发启动前",
                },
                {
                    "priority": "P1",
                    "category": "资源授权",
                    "topic": "纪要结构化模板研发排期",
                    "recommendation": "同步立项 2 人周前端模板配置",
                    "impact": "外部会议结论继续散落线下",
                    "owner": "数字化团队",
                    "deadline": "下周五",
                },
                {
                    "priority": "P1",
                    "category": "配套规则",
                    "topic": "主数据同步频次口径",
                    "recommendation": "先按 T+1 日终同步上线",
                    "impact": "接口联调口径反复返工",
                    "owner": "IT 架构组",
                    "deadline": "本月内",
                },
            ],
            "supports": [
                {
                    "blocker": "阻塞：既有系统接口文档缺版本说明",
                    "ask": "需协助：协调系统方提供只读字段清单",
                    "owner": "数据治理组",
                    "deadline": "本周五前",
                }
            ],
        }
        tiered_svg, w, h = decision_ask_svg(spec, colors)
        self.assertIn("P0 · 首要拍板", tiered_svg)
        self.assertIn("不决后果 / 阻塞影响", tiered_svg)
        self.assertIn("P1 · 资源授权", tiered_svg)
        self.assertIn("资源需求：需指定 1 名跨主体流程接口人", tiered_svg)
        self.assertNotIn("建议：建议", tiered_svg)
        self.assertNotIn("阻塞：阻塞", tiered_svg)
        self.assertNotIn("需协助：需协助", tiered_svg)
        self.assertLess(h, 490.0)

        # Legacy flat table opt-in triggers focus flag in copy_budget
        table_doc = {
            "schema_version": "0.1",
            "project_id": "tbl-warn",
            "revision": 1,
            "brief": {"audience": "管理层", "design_profile": profile_identity(), "palette_id": "classic"},
            "pages": [{
                "id": "p1-dec",
                "kind": "layout",
                "intent": "decision",
                "blocks": [
                    {"id": "hdr", "block": "slide_header", "title": "决策事项", "takeaway": "须优先拍板首项并配套授权次项"},
                    {"id": "da", "block": "decision_ask", "variant": "table", **spec},
                    {"id": "ft", "block": "source_footer", "text": "来源：审议底稿。"},
                ],
            }],
        }
        b_tbl = copy_budget(table_doc)
        self.assertIn("p1-dec", b_tbl["focus_flagged_pages"])
        self.assertTrue(any(f["category"] == "flat_table_for_tiered_decision" for f in b_tbl["pages"][0]["focus_flags"]))

    def test_enterprise_three_slide_theme_extraction_registry_and_build(self):
        # 1. Public Git repo ships empty enterprise-templates directory (README.md only, zero private templates!)
        self.assertTrue((ENTERPRISE_TEMPLATES_DIR / "README.md").is_file())
        subdirs = [p.name for p in ENTERPRISE_TEMPLATES_DIR.iterdir() if p.is_dir()]
        self.assertEqual(subdirs, [], f"Public Git enterprise-templates/ must have zero private subdirs, found {subdirs}")

        # 2. Extract synthetic 3-slide corporate template into isolated temp registry dir
        corp_pptx = self.root / "democorp_16_9.pptx"
        _make_three_slide_enterprise_pptx(corp_pptx)
        reg_root = self.root / "enterprise-templates"
        pack_dir = reg_root / "democorp-16x9"
        pack, manifest = extract_theme_pack(
            corp_pptx,
            pack_dir,
            pack_id="democorp-16x9",
            label="示例企业 16:9 标准模板",
            aliases=["示例企业", "DemoCorp", "DC-16x9"],
            scenarios=["通用汇报", "管理层审议"],
        )
        self.assertTrue(manifest.is_file())
        # Charcoal accent1 skipped -> picks corporate blue accent2 (#0077C8) as secondary brand accent!
        self.assertEqual(pack["palette"]["roles"]["primary"], "#333F48")
        self.assertEqual(pack["palette"]["roles"]["secondary"], "#0077C8")
        # All 3 roles extract full-bleed image backgrounds, content watermark baked light!
        self.assertEqual(pack["role_backgrounds"]["cover"]["kind"], "image")
        self.assertEqual(pack["role_backgrounds"]["content"]["kind"], "image")
        self.assertTrue(pack["role_backgrounds"]["content"].get("is_light_watermark"))
        self.assertEqual(pack["role_backgrounds"]["closing"]["kind"], "image")
        # Per-role logos & bottom-left blue confidentiality bar & automatic clearance
        self.assertIn("cover", pack["chrome"]["role_logos"])
        self.assertIn("content", pack["chrome"]["role_logos"])
        self.assertIn("closing", pack["chrome"]["role_logos"])
        self.assertEqual(pack["chrome"]["confidentiality_style"]["align"], "start")
        self.assertEqual(pack["chrome"]["confidentiality_style"]["color"], "#0077C8")
        self.assertGreaterEqual(pack["chrome"]["safe_padding"][3], 48)
        self.assertGreaterEqual(pack["chrome"]["header_right_clearance"], 120)

        # 3. Alias resolution matches Chinese name, shorthand, and phrase
        listed = list_enterprise_templates(extra_dirs=[reg_root])
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["id"], "democorp-16x9")
        self.assertEqual(resolve_enterprise_template("示例企业", extra_dirs=[reg_root]), manifest)
        self.assertEqual(resolve_enterprise_template("做一个示例企业模板的ppt", extra_dirs=[reg_root]), manifest)
        self.assertEqual(resolve_enterprise_template("democorp", extra_dirs=[reg_root]), manifest)

        # 4. Full build + ppt_runtime check + PPTX export + audit-checklist with Main + Backup + Closing!
        doc = {
            "schema_version": "0.1",
            "project_id": "democorp-deck",
            "revision": 1,
            "brief": {
                "audience": "管理层",
                "design_profile": profile_identity(),
                "theme_pack": str(manifest),
            },
            "pages": [
                {
                    "id": "p1-cover", "kind": "layout", "intent": "cover", "page_role": "cover", "section": "main", "justify": "center",
                    "job": "封面", "notes": "项目汇报封面。",
                    "blocks": [{"id": "cov", "block": "template_design", "design": "design.cover/split",
                                "content": {"title": "专项汇报", "subtitle": "跨主体流程优化方案", "topic": "分级拍板与备查分流", "department": "数字化部", "date": "2026-12-08"}}],
                },
                {
                    "id": "p2-decision", "kind": "layout", "intent": "decision", "section": "main",
                    "job": "分级拍板", "notes": "先拍板首要架构授权，再落实配套资源。",
                    "blocks": [
                        {"id": "hdr2", "block": "slide_header", "kicker": "提请决策", "title": "分级拍板与资源请示", "takeaway": "首定主体审批边界，配套授权模板研发"},
                        {"id": "da2", "block": "decision_ask", "decisions": [
                            {"priority": "P0", "category": "首要拍板", "topic": "主体决策权归属", "options": ["A：双线并行", "B：独立审批"], "recommendation": "采纳 A", "impact": "阻塞开发启动", "owner": "管理层", "deadline": "本周五"},
                            {"priority": "P1", "category": "资源授权", "topic": "纪要模板研发", "recommendation": "授权 2 人周投入", "impact": "纪要继续散落线下", "owner": "IT 部", "deadline": "下周五"},
                        ], "supports": [{"blocker": "缺接口字段清单", "ask": "提供只读字段说明", "owner": "数据组", "deadline": "周三前"}]},
                        {"id": "ft2", "block": "source_footer", "text": "来源：审议底稿。"},
                    ],
                },
                {
                    "id": "backup-divider", "kind": "layout", "intent": "section", "page_role": "divider", "section": "backup", "justify": "center",
                    "job": "备查分隔", "notes": "以下为备查材料。",
                    "blocks": [{"id": "bdiv", "block": "template_design", "design": "design.chapter/band",
                                "content": {"chapter_number": "BACKUP", "title": "备查材料", "description": "供问答追溯使用"}}],
                },
                {
                    "id": "p4-backup", "kind": "layout", "intent": "appendix", "page_role": "backup", "section": "backup",
                    "job": "口径备查", "notes": "主体边界核查表。",
                    "blocks": [
                        {"id": "hdr4", "block": "slide_header", "kicker": "BACKUP · 口径定义", "title": "主体与系统边界", "takeaway": "备查明确参与主体与承载系统的职责边界"},
                        {"id": "tbl4", "block": "evidence_table", "columns": ["类别", "名称", "职责边界"], "rows": [["主体", "母公司", "既有审批主链"], ["系统", "协同平台", "结构化纪要沉淀"]]},
                        {"id": "ft4", "block": "source_footer", "text": "来源：业务访谈记录。"},
                    ],
                },
                {
                    "id": "p5-closing", "kind": "layout", "intent": "section", "page_role": "closing", "section": "main", "justify": "end", "padding": [50, 26, 50, 56],
                    "job": "封底", "notes": "汇报结束。",
                    "blocks": [{"id": "ft5", "block": "source_footer", "text": "数字化部 · 2026-12-08"}],
                },
            ],
        }
        built = self.root / "built"
        receipt = build_project(doc, built, geometry_policy="computed")
        self.assertEqual(receipt["theme_pack"]["id"], "democorp-16x9")
        svg1 = (built / "svg_output/01_p1-cover.svg").read_text(encoding="utf-8")
        svg2 = (built / "svg_output/02_p2-decision.svg").read_text(encoding="utf-8")
        svg5 = (built / "svg_output/05_p5-closing.svg").read_text(encoding="utf-8")
        self.assertIn("theme-bg-img-cover", svg1)
        self.assertIn("theme-logo-cover", svg1)
        self.assertIn("theme-bg-img-content", svg2)
        self.assertIn("theme-logo-content", svg2)
        self.assertIn("保密级别", svg2)
        self.assertIn("theme-bg-img-closing", svg5)
        self.assertIn("theme-logo-closing", svg5)

        chk = ppt_runtime.check_project(built, built / "tokens.json")
        self.assertEqual(chk["status"], "pass")
        pptx_out = self.root / "democorp_deck.pptx"
        exp = ppt_runtime.export_project(built, pptx_out, built / "tokens.json")
        self.assertEqual(exp["status"], "pass")
        self.assertEqual(exp["counts"]["slides"], 5)

        cl = audit_checklist.build_audit_checklist(built, pptx_path=pptx_out)
        self.assertEqual(cl["main_page_count"], 3)
        self.assertEqual(cl["backup_page_count"], 2)

        # 5. CLI `templates` returns clean JSON even when public repo templates dir is empty
        cli_res = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPTS / "report_engine.py"), "templates"],
            capture_output=True, text=True, check=True,
        )
        cli_json = json.loads(cli_res.stdout)
        self.assertEqual(cli_json["count"], 0)
        self.assertEqual(cli_json["templates"], [])


if __name__ == "__main__":
    unittest.main()
