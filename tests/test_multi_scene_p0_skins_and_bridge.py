"""Stage P0 Regression & Contract Tests: 45/45 Skin Parity, Storyline Bridge Propagation & External Domain Priors.

Verifies:
1. Every single block in `SKIN_FAMILY_BY_BLOCK` (45/45) produces genuinely distinct compiled visual
   geometry/fills/strokes/rules across ALL skins in its family (even after stripping `data-htr-skin*`
   metadata), while preserving 100% identical text/data content (`0` text drift).
2. `decision_ask` and `fork_paths` produce visibly distinct `minimal_outline` vs `dark_header_body`
   native PPTX outputs with zero SVG quality checker errors.
3. `external_client_demo` and `external_advisory_review` domain priors cleanly separate client-facing
   low-border styles from advisory-review high-scrutiny grid/outline styles.
4. `presentation_storyline_bridge.py` propagates `scene_brief`, `audience_context`, `deck_skin_lock`,
   and recommended skins across `explicit_hint`, `explicit_split_combo`, and `auto_routed` pages.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

import presentation_compiler as pcomp  # noqa: E402
import presentation_storyline_bridge as bridge  # noqa: E402
import presentation_ui_blocks as pblocks  # noqa: E402
import presentation_ui_styles as pstyles  # noqa: E402
import ppt_runtime  # noqa: E402
from presentation_library import resolve_profile_tokens  # noqa: E402
from report_ppt import DEFAULT_TEMPLATE, load_template  # noqa: E402


def _strip_skin_attrs(compiled_obj) -> str:
    s = json.dumps(compiled_obj, sort_keys=True, ensure_ascii=False)
    return re.sub(r'data-htr-skin(?:-[a-z]+)?=\\"[^\\"]*\\"', "", s)


def _extract_all_texts(obj) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        if obj.get("type") == "canvas_svg" and isinstance(obj.get("svg"), str):
            root = ET.fromstring(obj["svg"])
            for el in root.iter():
                if el.tag.endswith("text"):
                    t = "".join(el.itertext()).strip()
                    if t:
                        out.append(t)
        elif obj.get("type") == "text":
            t = str(obj.get("text") or "").strip()
            if t:
                out.append(t)
        else:
            for v in obj.values():
                out.extend(_extract_all_texts(v))
    elif isinstance(obj, list):
        for it in obj:
            out.extend(_extract_all_texts(it))
    return out


class MultiSceneP0SkinsAndBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _, _, cls.tokens = load_template(
            DEFAULT_TEMPLATE,
            resolve_profile_tokens({"brief": {"palette_id": "classic"}, "pages": []}, None),
        )

    def test_01_all_45_skin_registered_blocks_have_true_visual_parity_and_zero_text_drift(self) -> None:
        fam_by_block = pstyles.SKIN_FAMILY_BY_BLOCK
        param_by_fam = pstyles.SKIN_PARAM_BY_FAMILY
        variants = {
            "card": list(pstyles.CARD_STYLE_VARIANTS.keys()),
            "table": list(pstyles.TABLE_STYLE_VARIANTS.keys()),
            "flow": list(pstyles.FLOW_STYLE_VARIANTS.keys()),
        }
        self.assertGreaterEqual(len(fam_by_block), 45)
        for bname, fam in sorted(fam_by_block.items()):
            with self.subTest(block=bname, family=fam):
                clean = bname.removeprefix("ui.")
                ex = pblocks.UI_BLOCKS[clean]["example"]
                param = param_by_fam[fam]
                sks = variants[fam]
                stripped_outputs: set[str] = set()
                base_texts: list[str] | None = None
                for sk in sks:
                    sx = copy.deepcopy(ex)
                    sx["id"] = f"t-{clean}"
                    sx[param] = sk
                    compiled = pblocks.lower_ui_block(sx, tokens=self.tokens)
                    txts = _extract_all_texts(compiled)
                    if base_texts is None:
                        base_texts = txts
                    else:
                        self.assertEqual(txts, base_texts, f"{bname} skin {sk} mutated visible text/data!")
                    stripped_outputs.add(_strip_skin_attrs(compiled))
                self.assertEqual(
                    len(stripped_outputs),
                    len(sks),
                    f"{bname} ({fam}) produced only {len(stripped_outputs)}/{len(sks)} distinct visual outputs",
                )

    def test_02_decision_ask_and_fork_paths_skin_diff_builds_clean_native_pptx(self) -> None:
        da_ex = copy.deepcopy(pblocks.UI_BLOCKS["decision_ask"]["example"])
        fp_ex = copy.deepcopy(pblocks.UI_BLOCKS["fork_paths"]["example"])
        doc = {
            "schema_version": "0.1",
            "project_id": "p0-skin-diff-pptx",
            "revision": 1,
            "brief": {"audience": "经营评审会", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1-da-min",
                    "kind": "layout",
                    "intent": "decision",
                    "padding": [50, 26, 50, 22],
                    "gap": 12,
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "决策卡 · minimal_outline", "takeaway": "细灰极简描边"},
                        {**da_ex, "id": "da1", "card_style": "minimal_outline"},
                    ],
                },
                {
                    "id": "p2-da-dark",
                    "kind": "layout",
                    "intent": "decision",
                    "padding": [50, 26, 50, 22],
                    "gap": 12,
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "决策卡 · dark_header_body", "takeaway": "深色实心标头白底卡"},
                        {**da_ex, "id": "da2", "card_style": "dark_header_body"},
                    ],
                },
                {
                    "id": "p3-fp-dark",
                    "kind": "layout",
                    "intent": "analysis",
                    "padding": [50, 26, 50, 22],
                    "gap": 12,
                    "blocks": [
                        {"id": "h3", "block": "slide_header", "title": "分岔图 · dark_header_body", "takeaway": "路径分岔皮肤生效验证"},
                        {**fp_ex, "id": "fp1", "card_style": "dark_header_body"},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-p0-skins-") as tmp:
            built = Path(tmp) / "built"
            pptx = Path(tmp) / "skins.pptx"
            pcomp.build_project(doc, built, geometry_policy="computed")
            self.assertEqual(ppt_runtime.check_project(built)["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(built, pptx, built / "tokens.json")["status"], "pass")
            svgs = sorted((built / "svg_output").glob("*.svg"))
            s1 = svgs[0].read_text(encoding="utf-8")
            s2 = svgs[1].read_text(encoding="utf-8")
            s3 = svgs[2].read_text(encoding="utf-8")
            self.assertNotEqual(s1, s2)
            # minimal_outline emits crisp hairline border without dark header bar;
            # dark_header_body emits an explicit solid dark header bar (hhdr) + white header ink.
            self.assertNotIn("-hhdr", s1)
            self.assertIn("-hhdr", s2)
            self.assertIn('fill="#333F48"', s2)
            self.assertIn('fill="#FFFFFF"', s2)
            # fork_paths with dark_header_body also carries real dark header geometry
            self.assertIn('fill="#333F48"', s3)

    def test_03_external_client_demo_vs_advisory_review_domain_skin_separation(self) -> None:
        client_ctx = {
            "raw_description": "外部客户高层与业务负责人",
            "scene_brief": {
                "audience_relation": "external_client",
                "decision_task": "对外客户演示试点效果，判断是否值得在自身站点验证",
                "medium": "live_projection",
            },
        }
        review_ctx = {
            "raw_description": "外部受托咨询审阅与独立审计专家",
            "scene_brief": {
                "audience_relation": "external_advisory_review",
                "decision_task": "独立审阅指标口径与抽查记录完整性，判断证据支持强度",
                "medium": "async_read",
            },
        }
        rec_tbl_client = pstyles.recommend_visual_skin("evidence_table", intent="试点观察对比", audience_context=client_ctx)
        rec_tbl_review = pstyles.recommend_visual_skin("evidence_table", intent="口径核查与证据审阅", audience_context=review_ctx)
        self.assertEqual(rec_tbl_client["recommended_skin"], "bottom_rule_white")
        self.assertEqual(rec_tbl_review["recommended_skin"], "full_grid_white")
        self.assertIn("external_client_demo", rec_tbl_client["detected_domains"])
        self.assertIn("external_advisory_review", rec_tbl_review["detected_domains"])

        rec_card_client = pstyles.recommend_visual_skin("option_cards", intent="客户演示要点", audience_context=client_ctx)
        rec_card_review = pstyles.recommend_visual_skin("option_cards", intent="独立审阅核查项", audience_context=review_ctx)
        self.assertEqual(rec_card_client["recommended_skin"], "top_accent_white")
        self.assertEqual(rec_card_review["recommended_skin"], "solid_outline_white")

    def test_04_storyline_bridge_propagates_scene_brief_and_skins_in_explicit_hint_and_split(self) -> None:
        storyline = {
            "storyline_version": "0.1",
            "project_id": "p0-bridge-propagation",
            "audience": "外部受托审阅与独立审计专家",
            "decision_goal": "核查试点口径与记录完整性，确认结论边界",
            "scene_brief": {
                "audience_relation": "external_advisory_review",
                "decision_task": "独立审阅指标口径与抽查记录",
                "medium": "async_read",
                "time_budget_seconds": 900,
                "allowed_scopes": ["public", "external_authorized"],
            },
            "pages": [
                {"id": "cover", "role": "cover", "title": "服务试点独立审阅材料"},
                {
                    "id": "p1-explicit-table",
                    "role": "evidence",
                    "title": "口径定义与核查表",
                    "claim": "三站数据支持前后比较，因果归因仍需独立验证",
                    "visual_hint": "evidence_table",
                    "source": "试点观察底稿",
                },
                {
                    "id": "p2-explicit-split",
                    "role": "diagnosis",
                    "title": "抽查缺口与路径影响",
                    "claim": "40 单抽查中有 12 单缺分派字段，须核查是否影响归因",
                    "visual_hint": "split:kpi_strip+fork_paths",
                    "source": "抽查台账",
                },
                {
                    "id": "p3-explicit-decision",
                    "role": "decision",
                    "title": "审阅结论与待核材料",
                    "claim": "建议分开核对指标计算与字段缺失，明确可复核边界",
                    "visual_hint": "decision_ask",
                    "source": "审阅口径",
                },
            ],
        }
        author, report = bridge.compile_storyline_to_author(storyline)
        self.assertIn("scene_brief", author["brief"])
        self.assertEqual(author["brief"]["scene_brief"]["audience_relation"], "external_advisory_review")

        # p1 explicit_hint evidence_table must receive full_grid_white (not None!)
        p1 = next(p for p in author["pages"] if p["id"] == "p1-explicit-table")
        self.assertEqual(p1["blocks"][1].get("table_style"), "full_grid_white")

        # p2 explicit split combo must propagate card_style onto BOTH children!
        p2 = next(p for p in author["pages"] if p["id"] == "p2-explicit-split")
        split_items = p2["blocks"][1]["items"]
        self.assertEqual(split_items[0].get("card_style"), "solid_outline_white")
        self.assertEqual(split_items[1].get("card_style"), "solid_outline_white")

        # p3 explicit_hint decision_ask inherits deck_skin_lock solid_outline_white!
        p3 = next(p for p in author["pages"] if p["id"] == "p3-explicit-decision")
        self.assertEqual(p3["blocks"][1].get("card_style"), "solid_outline_white")
        self.assertEqual(report["deck_visual_summary"]["deck_skin_lock"].get("table_style"), "full_grid_white")
        self.assertEqual(report["deck_visual_summary"]["deck_skin_lock"].get("card_style"), "solid_outline_white")


if __name__ == "__main__":
    unittest.main()
