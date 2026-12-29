"""HTR v1.1 Wave 1 & Wave 2 Governance, Playbook Blocks, and Audit Isolation Tests.

Locks every v1.1 upgrade deterministically:
  1. Wave 1.1: inspect_svg_governance / check-svg / doctor catch SVG shape ViewBox overflow,
               child-shape container piercing (v17 S08 bubble regression), and sibling card
               horizontal collisions (v16 S07 Card 3 +16px regression) with zero false positives.
  2. Wave 1.2: brief.compliance_guardrails + living sidecar mandate.json + `bd_cli.py mandate`
               enforce DOC_COMPLIANCE_FORBIDDEN_TERM across body, SVG, and speaker notes (with
               exempt_contexts), plus DOC_STALE_EMBEDDED_IMAGE.
  3. Wave 1.3: Orthogonal copy_budget profiles (`executive_speech` 200/260 unchanged default vs
               `advisory_readahead` 380/440 vs `playbook_manual` 520/580) across copy_budget,
               measure, build --for-audience, and standalone pptx_facts readback.
  4. Wave 1.4: report-audit 3-layer isolation contract (objective_mandates surfaced cleanly in
               checklist + inspect-brief with zero author spoilers; v1.1 narrative_interruption,
               image_claim_closure, and spatial_pointer checks scaffolded and verified).
  5. Wave 2.1: 3 new native playbook blocks (`ui.chat_dialogue`, `ui.folder_anatomy`,
               `ui.two_phase_loop`) compile cleanly, pass check-svg (>=9pt, 0 overflow/collision,
               cardRadius=0), resolve schema aliases, and export native PPTX.
  6. Wave 2.2: `split.align_heights` aligns image_card with sibling card heights, and
               `build --overwrite --safe-fallback` recovers gracefully if target PPTX is locked.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

PROJECT = Path(__file__).resolve().parents[1]
SRC = PROJECT / "skill-src"
SHARED = SRC / "shared"
OWN = SRC / "how-to-report"
ENGINE = OWN / "scripts" / "report_engine.py"
BD_CLI = SHARED / "scripts" / "bd_cli.py"

sys.path.insert(0, str(SHARED / "scripts"))
sys.path.insert(0, str(OWN / "scripts"))

import audit_checklist as ac  # noqa: E402
from pptx_copy_rules import (  # noqa: E402
    COPY_PROFILES,
    classify_copy,
    resolve_compliance_guardrails,
    resolve_copy_profile,
)
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_doctor import run_doctor  # noqa: E402
from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS, lower_ui_block, lower_ui_node  # noqa: E402
from presentation_zero_path import inspect_svg_governance  # noqa: E402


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


def _tiny_png_bytes() -> bytes:
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )


class TestV11Wave1AndWave2Governance(unittest.TestCase):
    # ------------------------------------------------------------------
    # Wave 1.1: SVG Shape ViewBox Overflow, Container Piercing & Card Collision
    # ------------------------------------------------------------------
    def test_01_svg_governance_catches_bubble_container_piercing_and_card_collision(self):
        # Regression 1: Speech bubble piercing bottom of grey outer frame by +4px (v17 S08 bug)
        piercing_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 566 408" width="566" height="408">'
            '<rect x="0" y="0" width="566" height="408" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="1.2"/>'
            '<rect x="0" y="0" width="566" height="32" fill="#333F48"/>'
            '<path d="M 64 336 L 490 336 Q 500 336 500 346 L 500 402 Q 500 412 490 412 L 64 412 Q 54 412 54 402 L 54 346 Q 54 336 64 336 Z" '
            'fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.15"/>'
            '<text x="66" y="370" font-size="14" fill="#111827">底部气泡穿透外框</text>'
            "</svg>"
        )
        gov1 = inspect_svg_governance(piercing_svg, slot_width=566, slot_height=408, card_radius=0)
        self.assertFalse(gov1["valid"])
        self.assertGreaterEqual(gov1["shape_clipped_count"], 1)
        self.assertGreaterEqual(gov1["container_overflow_count"], 1)
        self.assertAlmostEqual(gov1["container_overflows"][0]["overflow_bottom_px"], 4.0, places=1)

        # Regression 2: Shifted Step 3 card colliding +4px into Step 4 card (v16 S07 P0 bug)
        colliding_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 616 300" width="616" height="300">'
            '<rect x="0" y="0" width="616" height="300" fill="#FFFFFF" stroke="#CBD5E1"/>'
            '<rect x="10" y="100" width="140" height="70" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<rect x="162" y="100" width="140" height="70" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<rect x="330" y="100" width="140" height="70" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<rect x="466" y="100" width="140" height="70" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<text x="20" y="130" font-size="14" fill="#111827">卡片一</text>'
            "</svg>"
        )
        gov2 = inspect_svg_governance(colliding_svg, slot_width=616, slot_height=300, card_radius=0)
        self.assertFalse(gov2["valid"])
        self.assertEqual(gov2["card_collision_count"], 1)
        self.assertAlmostEqual(gov2["card_collisions"][0]["overlap_x_px"], 4.0, places=1)

        # Clean non-colliding sibling cards + nested pill inside full row MUST pass with 0 false positives
        clean_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 616 300" width="616" height="300">'
            '<rect x="0" y="0" width="616" height="300" fill="#FFFFFF" stroke="#CBD5E1"/>'
            '<rect x="16" y="20" width="580" height="32" fill="#FFFFFF" stroke="#CBD5E1"/>'
            '<rect x="16" y="20" width="158" height="32" fill="#EDF5FC"/>'
            '<rect x="10" y="100" width="140" height="70" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<rect x="162" y="100" width="140" height="70" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<rect x="314" y="100" width="140" height="70" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<rect x="466" y="100" width="140" height="70" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<text x="26" y="40" font-size="13" fill="#111827">正常嵌套胶囊</text>'
            "</svg>"
        )
        gov3 = inspect_svg_governance(clean_svg, slot_width=616, slot_height=300, card_radius=0)
        self.assertTrue(gov3["valid"], gov3)
        self.assertEqual(gov3["card_collision_count"], 0)
        self.assertEqual(gov3["container_overflow_count"], 0)

        # Doctor also emits DOC_SVG_SHAPE_OVERFLOW and DOC_SVG_CARD_COLLISION
        author = {
            "schema_version": "0.1", "project_id": "svg-geom-doc", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [
                {"id": "p1", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "气泡破框检测"},
                    {"id": "s1", "block": "custom_svg", "svg": piercing_svg},
                ]},
                {"id": "p2", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "卡片碰撞检测"},
                    {"id": "s2", "block": "custom_svg", "svg": colliding_svg},
                ]},
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-geom-doc-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        codes = {f["code"] for f in (rep["blockers"] + rep["warnings"])}
        self.assertIn("DOC_SVG_SHAPE_OVERFLOW", codes)
        self.assertIn("DOC_SVG_CARD_COLLISION", codes)

    # ------------------------------------------------------------------
    # Wave 1.2: Living Mandate (mandate.json + bd_cli.py mandate) & Compliance Scan
    # ------------------------------------------------------------------
    def test_02_living_mandate_cli_and_doctor_forbidden_terms_and_stale_image(self):
        with tempfile.TemporaryDirectory(prefix="htr-mandate-") as td:
            root = Path(td)
            mandate_path = root / "mandate.json"
            r = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(BD_CLI), "mandate",
                 "--file", str(mandate_path),
                 "--add-forbidden", "Claude,MCP,.trellis/",
                 "--add-exempt", "Anthropic",
                 "--add-boundary", "业务写轻量Skill、IT归口部署安全",
                 "--add-mandate", "30%趋势+70%实操",
                 "--copy-profile", "playbook_manual"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertTrue(mandate_path.is_file())

            # Create an intentionally stale self-proof PNG (>2h older than author.json)
            stale_img = root / "old_tree.png"
            stale_img.write_bytes(_tiny_png_bytes())
            old_ts = time.time() - 7200
            os.utime(stale_img, (old_ts, old_ts))

            author = {
                "schema_version": "0.1", "project_id": "mandate-test", "revision": 1,
                "brief": {
                    "audience": "党委领导", "report_type": "advisory",
                    "palette_id": "classic", "design_profile": "report-14pt",
                    "bd_bypass_reason": "unit test",
                    "compliance_guardrails": {"self_proof_images": ["old_tree.png"]},
                },
                "sources": [], "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "notes": "背景说明引用 Anthropic 报告，但不应出现 MCP 工具字样。",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "合规红线自动拦截验证"},
                        {"id": "s1", "block": "custom_svg", "svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"><text x="20" y="40" font-size="14">Claude 样例与 .trellis/</text></svg>'},
                        {"id": "img1", "block": "image_card", "path": "old_tree.png", "height": 120},
                        {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                    ],
                }],
            }
            ap = root / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")

            merged = resolve_compliance_guardrails(author, root)
            self.assertIn("Claude", merged["forbidden_terms"])
            self.assertIn("MCP", merged["forbidden_terms"])
            self.assertIn("30%趋势+70%实操", merged["audience_mandates"])

            rep = run_doctor(author_path=ap, run_preflight=False)
            blocker_hits = [b for b in rep["blockers"] if b["code"] == "DOC_COMPLIANCE_FORBIDDEN_TERM"]
            actuals = " | ".join(b["actual"] for b in blocker_hits)
            self.assertIn("Claude", actuals)
            self.assertIn(".trellis/", actuals)
            self.assertIn("MCP", actuals)
            self.assertNotIn("Anthropic", actuals)
            warn_codes = {w["code"] for w in rep["warnings"]}
            self.assertIn("DOC_STALE_EMBEDDED_IMAGE", warn_codes)

    # ------------------------------------------------------------------
    # Wave 1.3: Orthogonal copy_budget Tiers (default 200/260 preserved!)
    # ------------------------------------------------------------------
    def test_03_copy_budget_tiered_profiles_preserve_default_and_unlock_advisory_playbook(self):
        self.assertEqual(resolve_copy_profile({}), "executive_speech")
        self.assertEqual(COPY_PROFILES["executive_speech"]["zh_main"], 200)
        self.assertEqual(COPY_PROFILES["advisory_readahead"]["zh_main"], 380)
        self.assertEqual(COPY_PROFILES["playbook_manual"]["zh_main"], 520)

        # 310 Chinese chars: FAILS default executive_speech (200), PASSES advisory_readahead (380) & playbook_manual (520)
        c_def = classify_copy(310, 310, "zh", False)
        c_adv = classify_copy(310, 310, "zh", False, copy_profile="advisory_readahead")
        c_ply = classify_copy(470, 470, "zh", False, copy_profile="playbook_manual")
        c_ply_over = classify_copy(560, 560, "zh", False, copy_profile="playbook_manual")

        self.assertTrue(c_def["exceeds_user_200_limit"])
        self.assertEqual(c_def["char_limit"], 200)
        self.assertFalse(c_adv["exceeds_user_200_limit"])
        self.assertEqual(c_adv["char_limit"], 380)
        self.assertFalse(c_ply["exceeds_user_200_limit"])
        self.assertEqual(c_ply["char_limit"], 520)
        self.assertTrue(c_ply_over["exceeds_user_200_limit"])

        # End-to-end build --for-audience with playbook_manual & ~310-char slide passes PPTX gate!
        with tempfile.TemporaryDirectory(prefix="htr-profile-") as td:
            root = Path(td)
            long_prose = "本页以实操手册方式拆解轻量岗位技能目录结构、触发词边界与五类常见排障方案，确保非技术岗位同事无需手写代码即可按步照做并稳定复用。" * 4
            author = {
                "schema_version": "0.1", "project_id": "playbook-tier-test", "revision": 1,
                "brief": {
                    "audience": "党委领导", "report_type": "advisory",
                    "copy_profile": "playbook_manual",
                    "palette_id": "classic", "design_profile": "report-14pt",
                    "bd_bypass_reason": "unit test",
                },
                "sources": [], "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "01", "title": "实操手册字数分档验证", "takeaway": "显式声明 playbook_manual 时支持至 520 字"},
                        {"id": "fa1", "block": "folder_anatomy", "title": "目录结构", "items": [
                            {"name": "SKILL.md", "desc": "核心规程与正反样例"},
                            {"name": "references/", "desc": "长范本单层目录"},
                        ]},
                        {"id": "c1", "block": "callout_banner", "label": "操作要点", "text": long_prose},
                        {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                    ],
                }],
            }
            budget = copy_budget(author)
            self.assertEqual(budget["copy_profile"], "playbook_manual")
            self.assertEqual(budget["exceeds_user_200_pages"], [])
            self.assertEqual(budget["pages"][0]["char_limit"], 520)

            ap = root / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rb = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "build", "--overwrite", "--for-audience",
                 "--geometry-policy", "computed", "--input", "author.json", "--output", "built", "--pptx", "out.pptx"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(rb.returncode, 0, rb.stdout + rb.stderr)
            out = json.loads(rb.stdout)
            self.assertEqual(out["audience_gate"]["blockers"], [])

    # ------------------------------------------------------------------
    # Wave 1.4: report-audit 3-Layer Isolation & 3 New Mandatory Checks
    # ------------------------------------------------------------------
    def test_04_audit_3_layer_isolation_and_v11_checks_enforced(self):
        with tempfile.TemporaryDirectory(prefix="htr-audit-v11-") as td:
            root = Path(td)
            author = {
                "schema_version": "0.1", "project_id": "audit-v11", "revision": 1,
                "brief": {
                    "audience": "公司党委领导", "report_type": "advisory",
                    "copy_profile": "playbook_manual",
                    "palette_id": "classic", "design_profile": "report-14pt",
                    "bd_bypass_reason": "unit test",
                    "compliance_guardrails": {
                        "forbidden_terms": ["Claude", "MCP"],
                        "boundary_rules": ["业务写轻量 Skill、IT 兜底部署"],
                        "audience_mandates": ["30% 趋势 + 70% 实操"],
                    },
                },
                "sources": [], "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "01", "title": "审计隔离契约验证", "takeaway": "客观约束直达盲审员"},
                        UI_BLOCKS["folder_anatomy"]["example"],
                        {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                    ],
                }],
            }
            ap = root / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rb = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "build", "--overwrite", "--for-audience",
                 "--geometry-policy", "computed", "--input", "author.json", "--output", "built", "--pptx", "out.pptx"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(rb.returncode, 0, rb.stdout + rb.stderr)

            cl = ac.build_audit_checklist(root / "built", pptx_path=root / "out.pptx")
            self.assertIn("objective_mandates", cl)
            self.assertEqual(cl["objective_mandates"]["audience"], "公司党委领导")
            self.assertIn("30% 趋势 + 70% 实操", cl["objective_mandates"]["audience_mandates"])
            self.assertIn("Claude", cl["objective_mandates"]["forbidden_terms"])

            brief = ac.build_auditor_inspect_brief(root / "built")
            self.assertEqual(brief["objective_mandates"]["copy_profile"], "playbook_manual")

            scaf = ac.build_audit_scaffold(cl, build_dir=root / "built", pptx_path=root / "out.pptx", include_blind_storyline=True)
            bf = scaf["blind_first_read_reconstruction"]
            for key in ("narrative_interruption_check", "image_claim_closure_check", "spatial_pointer_check", "mandates_verified"):
                self.assertIn(key, bf)
            # Leaving TODO in any of the 3 new checks MUST fail verify_audit_results
            with self.assertRaises(ac.AuditValidationError):
                ac.verify_audit_results(cl, scaf, build_dir=root / "built", pptx_path=root / "out.pptx")

    # ------------------------------------------------------------------
    # Wave 2.1: 3 New Native Playbook Blocks (chat_dialogue, folder_anatomy, two_phase_loop)
    # ------------------------------------------------------------------
    def test_05_new_playbook_blocks_pass_svg_governance_and_schema_aliases(self):
        toks = _sharp_tokens()
        for blk in ("chat_dialogue", "folder_anatomy", "two_phase_loop"):
            with self.subTest(block=blk):
                self.assertIn(blk, UI_BLOCKS)
                self.assertIn(blk, DIAGRAM_BLOCKS)
                node = lower_ui_block(UI_BLOCKS[blk]["example"], tokens=toks)
                self.assertEqual(node["element"]["type"], "canvas_svg")
                svg = node["element"]["svg"]
                gov = inspect_svg_governance(svg, slot_width=900, slot_height=460, min_pt=9.0, card_radius=0.0)
                self.assertTrue(gov["valid"], f"{blk} failed SVG governance: {gov}")
                self.assertEqual(gov["shape_clipped_count"], 0)
                self.assertEqual(gov["container_overflow_count"], 0)
                self.assertEqual(gov["card_collision_count"], 0)
                self.assertEqual(gov["rounded_rect_count"], 0)

        # Verify intuitive schema aliases resolve directly to the 3 new blocks
        r_s = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(ENGINE), "schema", "chat_window,dir_tree,workflow_loop"],
            cwd=PROJECT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(r_s.returncode, 0, r_s.stdout + r_s.stderr)
        ids = [s["id"] for s in json.loads(r_s.stdout)["schemas"]]
        self.assertEqual(ids, ["ui.chat_dialogue", "ui.folder_anatomy", "ui.two_phase_loop"])

    # ------------------------------------------------------------------
    # Wave 2.2: split.align_heights & build --safe-fallback
    # ------------------------------------------------------------------
    def test_06_split_align_heights_and_build_safe_fallback_on_locked_pptx(self):
        toks = _sharp_tokens()
        sp_node = lower_ui_node(
            {
                "id": "sp-align", "block": "split", "ratios": [45, 55], "gap": 12, "align_heights": True,
                "items": [
                    {"id": "ic1", "block": "image_card", "path": "demo.png", "caption": "脱敏原型"},
                    {"id": "sv1", "block": "custom_svg", "svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 326 164"><rect x="0" y="0" width="326" height="164" fill="#FFFFFF"/></svg>', "height": 164},
                ],
            },
            tokens=toks,
            slot_width=560.0,
            slot_height=200.0,
        )
        self.assertEqual(sp_node.get("align"), "stretch")
        img_col = sp_node["children"][0]
        img_leaf = next(ch for ch in img_col["children"] if ch["id"].endswith("--img"))
        # Auto-fitted height leaves room for caption + border so total aligns cleanly to 164px
        self.assertGreaterEqual(img_leaf["height"], 100.0)
        self.assertLessEqual(img_leaf["height"], 140.0)

        # Verify --safe-fallback creates timestamped sibling PPTX when target unlink hits PermissionError
        with tempfile.TemporaryDirectory(prefix="htr-fallback-") as td:
            root = Path(td)
            author = {
                "schema_version": "0.1", "project_id": "fb-test", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt", "bd_bypass_reason": "unit test"},
                "sources": [], "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "文件占用回退测试"},
                        UI_BLOCKS["folder_anatomy"]["example"],
                        {"id": "f1", "block": "source_footer", "text": "来源：测试。"},
                    ],
                }],
            }
            ap = root / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            locked = root / "locked.pptx"
            locked.write_bytes(b"locked-placeholder")

            import argparse
            import report_engine as re_mod

            orig_unlink = Path.unlink

            def _guarded_unlink(self_p, missing_ok=False):
                if self_p.resolve() == locked.resolve():
                    raise PermissionError("simulated PowerPoint lock")
                return orig_unlink(self_p, missing_ok=missing_ok)

            args = argparse.Namespace(
                input=ap, output=root / "built", template=re_mod.DEFAULT_TEMPLATE, tokens=None,
                pptx=locked, overwrite=True, safe_fallback=True, doctor=False,
                sources=[], render_pngs=False, for_audience=False, allow_text_wall=False,
                geometry_policy="computed", assets=root, prev_author=None,
            )
            with mock.patch.object(Path, "unlink", _guarded_unlink):
                res = re_mod.build_author(ap, args, asset_root=root)
            self.assertTrue(res.get("fallback_used"))
            self.assertNotEqual(Path(res["pptx"]).resolve(), locked.resolve())
            self.assertTrue(Path(res["pptx"]).is_file())


if __name__ == "__main__":
    unittest.main()
