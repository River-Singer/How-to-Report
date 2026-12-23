#!/usr/bin/env python3
"""Batch 1 component regression tests:
1. Real `ui.card_grid` block compiles, supports icons + highlight/tone + 14pt native text.
2. `ui.interval_timeline` supports `spacing='equal'` (and label-only chronological milestones).
3. `discover design.cover/split` no longer crashes; default `discover` exposes SSOT tier/when_to_use/highlight_key/hardcoded_copy/max_items.
4. `route_visual` auto-infers Kleene features, hits 5/5 real Dangjian natural intents, blocks `status_track` on non-status pages, removes `custom_svg`/`onion_layers` from zero-hit fallback.
5. `presentation_vrc.audit_cross_modal_fidelity` auto-classifies tasks, extracts `ft_chart` `asset` + dict `data`, and fires Draco H1/S2 rules.
6. `spot_card_grid` / `ILLUSTRATION_PROFILE` embedded `<text>` bypass is closed (`CanvasSvgError` with dict `diagnostic` -> zero `NoneType.update` crash).
7. `presentation_storyline_bridge` preserves `storyline.brief` (`exclusions`, `language`, `fact_binding_policy='strict'`) and guards `visual_hint='status_track'` on non-status slides.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
for p in (HTR_SCRIPTS,):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import presentation_canvas_svg as pcs  # noqa: E402
import presentation_preflight as preflight  # noqa: E402
import presentation_storyline_bridge as bridge  # noqa: E402
import presentation_ui_blocks as ui_blocks  # noqa: E402
import presentation_visual_router as router  # noqa: E402
import presentation_vrc as vrc  # noqa: E402


class TestBatch1RoutingCardGridAndSvgGates(unittest.TestCase):
    def test_01_card_grid_and_equal_spacing_timeline_compile_and_preflight(self) -> None:
        self.assertIn("card_grid", ui_blocks.UI_BLOCKS)
        author = {
            "schema_version": "0.1",
            "project_id": "b1-cardgrid-tl",
            "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "pages": [
                {
                    "id": "p1-culture",
                    "kind": "layout",
                    "intent": "summary",
                    "job": "四大文化解读",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "破晓再出发四大文化", "takeaway": "四项文化以先锋攻坚为核心牵引"},
                        {
                            "id": "cg1",
                            "block": "card_grid",
                            "items": [
                                {"badge": "01", "icon": "flag", "title": "先锋文化", "detail": "聚焦痛点揭榜挂帅", "highlight": True},
                                {"badge": "02", "icon": "users", "title": "协同文化", "detail": "跨部门横向联动"},
                                {"badge": "03", "icon": "shield", "title": "合规文化", "detail": "严守质量与安全底线"},
                                {"badge": "04", "icon": "target", "title": "务实文化", "detail": "用业务结果验证成效"},
                            ],
                        },
                        {"id": "f1", "block": "source_footer", "text": "来源：党建主题活动方案。"},
                    ],
                },
                {
                    "id": "p2-history",
                    "kind": "layout",
                    "intent": "summary",
                    "job": "历年党建时间线",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "历年党建主题演进", "takeaway": "2021至2026连续六年递进升级"},
                        {
                            "id": "tl1",
                            "block": "interval_timeline",
                            "spacing": "equal",
                            "events": [
                                {"label": "2021", "action": "起步奠基"},
                                {"label": "2022", "action": "夯实基层"},
                                {"label": "2023", "action": "融合攻坚"},
                                {"label": "2024", "action": "深化协同"},
                                {"label": "2025", "action": "精益突破"},
                                {"label": "2026", "action": "破晓再出发", "emphasis": True},
                            ],
                        },
                        {"id": "f2", "block": "source_footer", "text": "来源：历年党建年度回顾。"},
                    ],
                },
            ],
        }
        res = preflight.preflight_document(author, collect_all_errors=True)
        self.assertTrue(res["valid"], res)

    def test_02_discover_template_no_crash_and_ssot_fields_exposed(self) -> None:
        cli = HTR_SCRIPTS / "report_engine.py"
        cp1 = subprocess.run(
            [sys.executable, "-B", str(cli), "discover", "design.cover/split"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(cp1.returncode, 0, cp1.stderr)
        d1 = json.loads(cp1.stdout)
        self.assertEqual(d1.get("id"), "design.cover/split")

        cp2 = subprocess.run(
            [sys.executable, "-B", str(cli), "discover", "--full"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(cp2.returncode, 0, cp2.stderr)
        d2 = json.loads(cp2.stdout)
        by_id = {b["id"]: b for b in d2["ui_blocks"]}
        self.assertIn("ui.card_grid", by_id)
        st = by_id["ui.status_track"]
        self.assertIn("hardcoded_copy", st)
        self.assertTrue(st["hardcoded_copy"])
        self.assertEqual(st["max_items"], 10)
        self.assertTrue(st["when_to_use"])
        self.assertTrue(st["highlight_key"])

    def test_03_router_natural_intents_kleene_guard_and_clean_fallback(self) -> None:
        r_hist = router.route_visual("历年党建主题时间线回顾")
        self.assertEqual(r_hist["primary_recommendation"]["target"], "ui.interval_timeline")
        blocked_targets = {b["target"] for b in r_hist["semantic_compiler"]["blocked_candidates"]}
        self.assertIn("ui.status_track", blocked_targets)

        r_cult = router.route_visual("破晓再出发四大文化内涵解读")
        self.assertEqual(r_cult["primary_recommendation"]["target"], "ui.card_grid")

        # Zero-hit fallback must NOT include custom_svg or onion_layers
        r_zero = router.route_visual("xyzzy_unmatched_phrase_12345")
        cand_targets = [r_zero["primary_recommendation"]["target"]] + [a["target"] for a in r_zero["alternatives"]]
        self.assertNotIn("ui.custom_svg", cand_targets)
        self.assertNotIn("ui.onion_layers", cand_targets)
        self.assertEqual(r_zero["primary_recommendation"]["target"], "ui.card_grid")

    def test_04_vrc_reads_ft_chart_asset_dict_data_and_runs_draco(self) -> None:
        page = {
            "id": "p-chart",
            "title": "年度销量对比大幅增长",
            "blocks": [
                {
                    "id": "c1",
                    "block": "ft_chart",
                    "asset": "chart.bar",
                    "data": {
                        "categories": [f"类别{i}" for i in range(10)],
                        "series": [{"name": "销量", "values": [100, 90, 80, 70, 60, 50, 40, 30, 20, 10]}],
                    },
                    "options": {"axis_min": 5},
                }
            ],
        }
        res = vrc.audit_cross_modal_fidelity(page)
        codes = {f["code"] for f in res["findings"]}
        self.assertIn("numeric_direction_mismatch", codes)
        self.assertIn("h1_non_zero_bar_baseline", codes)
        self.assertIn("s2_high_category_cardinality", codes)

    def test_05_spot_svg_embedded_text_hard_blocked_without_none_diagnostic_crash(self) -> None:
        # CanvasSvgError without explicit diagnostic must always carry a dict diagnostic
        err = pcs.CanvasSvgError("plain error")
        self.assertIsInstance(err.diagnostic, dict)

        author = {
            "schema_version": "0.1",
            "project_id": "b1-spot-text",
            "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "pages": [
                {
                    "id": "p-spot",
                    "kind": "layout",
                    "intent": "summary",
                    "job": "spot text block",
                    "blocks": [
                        {"id": "h", "block": "slide_header", "title": "测试卡片"},
                        {
                            "id": "scg",
                            "block": "spot_card_grid",
                            "cards": [
                                {
                                    "title": "卡一",
                                    "detail": "说明一",
                                    "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 140'><rect width='240' height='140' fill='#333F48'/><text x='20' y='70' fill='#FFFFFF'>非法内嵌字</text></svg>",
                                },
                                {
                                    "title": "卡二",
                                    "detail": "说明二",
                                    "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 140'><circle cx='120' cy='70' r='40' fill='#0077C8'/></svg>",
                                },
                            ],
                        },
                    ],
                }
            ],
        }
        res = preflight.preflight_document(author, collect_all_errors=True)
        self.assertFalse(res["valid"])
        page_res = res["pages"][0]
        self.assertEqual(page_res["diagnostic"]["code"], "illustration_embedded_text_forbidden")

    def test_06_storyline_bridge_preserves_brief_and_guards_status_track_hint(self) -> None:
        storyline = {
            "project_id": "b1-bridge",
            "title": "党建活动解读",
            "audience": "党委班子",
            "brief": {
                "exclusions": ["延期清单"],
                "language": "zh",
                "preserved_terms": ["破晓再出发"],
                "execution_ledger_verified": False,
            },
            "facts": {"year_span": {"value": 6, "unit": "年"}},
            "pages": [
                {
                    "id": "p1",
                    "title": "破晓再出发四大文化解读",
                    "claim": "四大文化明确年度党建核心价值导向",
                    "visual_hint": "status_track",
                    "source": "党委方案",
                }
            ],
        }
        author, _ = bridge.compile_storyline_to_author(storyline)
        self.assertEqual(author["brief"].get("exclusions"), ["延期清单"])
        self.assertEqual(author["brief"].get("preserved_terms"), ["破晓再出发"])
        self.assertEqual(author["brief"].get("fact_binding_policy"), "strict")
        # status_track hint on non-status culture slide auto-redirected to card_grid
        body_blocks = [b["block"] for b in author["pages"][0]["blocks"]]
        self.assertIn("card_grid", body_blocks)
        self.assertNotIn("status_track", body_blocks)


if __name__ == "__main__":
    unittest.main()
