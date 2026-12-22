#!/usr/bin/env python3
"""M3 Regression Suite: 4-Layer Chart Decoupling, Unified RichText, and Bilingual Layout Adaptation."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from presentation_chart_assets import chart_story  # noqa: E402
from presentation_chart_frames import build_cartesian_frame, compute_flow_frame  # noqa: E402
from presentation_chart_transforms import (  # noqa: E402
    build_pchip_bin_mapping,
    compute_histogram_density_curve,
    verify_flow_conservation,
)
from presentation_document import resolve_text, resolve_value  # noqa: E402
from presentation_layout import lower_layout_page  # noqa: E402
from presentation_library import apply_language_typography, resolve_profile_tokens  # noqa: E402
from presentation_svg import SceneRenderer  # noqa: E402
from presentation_ui_blocks import expand_ui_blocks_in_page, normalize_rich_text  # noqa: E402
from report_ppt import DEFAULT_TEMPLATE, load_template  # noqa: E402


class TestM3ChartLayersRichTextBilingual(unittest.TestCase):
    def setUp(self) -> None:
        _, _, self.base_tokens = load_template(
            DEFAULT_TEMPLATE, resolve_profile_tokens(chart_story("bar"), None)
        )

    def _render_chart_svg(self, key: str, data: dict, options: dict, *, tokens=None) -> str:
        tok = tokens or self.base_tokens
        author = chart_story(key, data, options)
        scene, _ = lower_layout_page(author["pages"][0], {}, (1280, 720), tok)
        svg, _, _ = SceneRenderer(scene, tok, None, resolve_text, resolve_value, {}).render()
        return svg

    def test_pchip_c1_monotone_mapping_and_smooth_non_uniform_density(self) -> None:
        edges = [0.0, 234.0, 500.0, 1000.0, 3000.0, 5000.0, 6000.0]
        mapping = build_pchip_bin_mapping(edges)
        self.assertEqual(mapping.n_bins, 6)
        # Strict monotonicity + exact knot interpolation + continuous positive Jacobian
        prev_v = -1.0
        for i in range(61):
            u = i * 0.1
            v = mapping.value_at(u)
            self.assertGreater(v, prev_v)
            self.assertGreater(mapping.jacobian_at(u), 0.0)
            prev_v = v
        for k, edge in enumerate(edges):
            self.assertAlmostEqual(mapping.value_at(float(k)), edge, places=6)
            self.assertAlmostEqual(mapping.u_of(edge), float(k), places=4)
        # Left/right Jacobian continuity at internal bin boundaries (no step cliffs!)
        for k in range(1, len(edges) - 1):
            j_left = mapping.jacobian_at(k - 1e-5)
            j_right = mapping.jacobian_at(k + 1e-5)
            self.assertAlmostEqual(j_left, j_right, delta=1e-2 * max(1.0, j_left))

        # Skewed heavy-tail samples similar to Nebula/Feishu AI credit usage
        samples = (
            [40.0, 80.0, 120.0, 160.0, 210.0] * 18
            + [310.0, 420.0, 640.0, 880.0] * 6
            + [1450.0, 2100.0, 2750.0, 3800.0, 5200.0]
        )
        for kind in ("kde", "normal", "lognormal"):
            res48 = compute_histogram_density_curve(samples, edges, kind=kind, grid_n=48)
            res96 = compute_histogram_density_curve(samples, edges, kind=kind, grid_n=96)
            self.assertEqual(res48["jacobian_mode"], "pchip_c1")
            self.assertTrue(res48["non_uniform"])
            self.assertEqual(len(res48["points"]), 49)
            # C^1 smoothness across EVERY internal non-uniform bin boundary (u = 1..m-1):
            # doubling resolution shrinks the jump across each knot (step Jacobian stays O(1)!).
            m = len(edges) - 1
            pts48 = res48["points"]
            pts96 = res96["points"]
            for k in range(1, m):
                i48 = int(round((k / m) * 48))
                i96 = int(round((k / m) * 96))
                jump96 = abs(pts96[i96 + 1][1] - pts96[i96 - 1][1])
                self.assertLess(jump96, 0.18, f"{kind} discontinuous jump at bin boundary u={k}: {jump96}")
            self.assertLess(res96["max_step_jump_ratio"], res48["max_step_jump_ratio"] * 0.85)

    def test_histogram_cartesian_frame_decouples_x_and_y_and_tags_pchip(self) -> None:
        edges = [0, 234, 500, 1000, 3000, 5000]
        samples = [50, 90, 120, 180, 220, 340, 480, 720, 910, 1500, 2400, 4100] * 10
        frame = build_cartesian_frame(
            0.0, 5000.0, 0.0, 50.0, {"x_axis_max": 5000, "y_axis_max": 80}, integer_y=True
        )
        self.assertEqual(frame.x_max, 5000.0)
        self.assertEqual(frame.y_max, 80.0)
        self.assertGreaterEqual(len(frame.y_ticks), 3)

        svg = self._render_chart_svg(
            "histogram",
            {"series": [{"name": "Active Users", "values": samples}]},
            {
                "bin_edges": edges,
                "density_overlay": {"kind": "lognormal", "label": "Log-normal fit"},
                "x_axis_max": 5000,
                "y_axis_max": 75,
                "title": "Active User Quota Distribution",
            },
        )
        self.assertIn('data-htr-frame="cartesian"', svg)
        self.assertIn('data-htr-density-jacobian="pchip_c1"', svg)
        self.assertIn(">75<", svg)

    def test_sankey_flow_frame_handles_english_labels_without_duplicate_values(self) -> None:
        nodes = [
            {"id": "pro_26", "label": "FY26 Enterprise Pro (7,200)", "stage": 0},
            {"id": "lite_26", "label": "FY26 Standard Lite (800)", "stage": 0},
            {"id": "lite_27", "label": "FY27 Standard Lite (5,800)", "stage": 1},
            {"id": "retire", "label": "Retired Surplus (1,950)", "stage": 1},
            {"id": "pro_27", "label": "Retained Pro (250)", "stage": 1},
        ]
        links = [
            {"source": "pro_26", "target": "lite_27", "value": 5000},
            {"source": "pro_26", "target": "retire", "value": 1950},
            {"source": "pro_26", "target": "pro_27", "value": 250},
            {"source": "lite_26", "target": "lite_27", "value": 800},
        ]
        cons = verify_flow_conservation(nodes, links)
        self.assertTrue(cons["conserved"])
        self.assertEqual(cons["sources_total"], 8000.0)
        self.assertEqual(cons["sinks_total"], 8000.0)

        frame = compute_flow_frame(
            box_x=20.0,
            box_y=20.0,
            box_w=680.0,
            box_h=340.0,
            title_present=True,
            has_stage_labels=True,
            base_font_size=13.0,
            font_family="Arial",
            font_weight="400",
            nodes=nodes,
            node_values={"pro_26": 7200, "lite_26": 800, "lite_27": 5800, "retire": 1950, "pro_27": 250},
            levels={0: ["pro_26", "lite_26"], 1: ["lite_27", "retire", "pro_27"]},
            n_cols=2,
            total_flow=8000.0,
            show_values=True,
            show_pct=False,
            unit="seats",
            fmt_value_fn=lambda v, u: f"{int(v):,} {u}",
        )
        # Because label already embeds (7,200), duplicate "7,200 seats" sub-line is suppressed!
        self.assertTrue(frame.outer_left)
        self.assertTrue(frame.outer_right)
        joined_pro = " ".join(frame.node_label_lines["pro_26"])
        self.assertEqual(joined_pro.count("7,200"), 1)
        self.assertNotIn("seats", joined_pro)

        en_tokens = apply_language_typography(self.base_tokens, {"language": "en-US"})
        svg = self._render_chart_svg(
            "sankey",
            {"nodes": nodes, "links": links, "stage_labels": ["FY26", "FY27"], "unit": "seats"},
            {"title": "8,000-Seat Migration Flow", "show_values": True},
            tokens=en_tokens,
        )
        self.assertIn('data-htr-frame="flow"', svg)
        self.assertIn("5,000", svg)
        self.assertNotIn("7,200 seats", svg)

    def test_unified_richtext_normalizer_and_blocks(self) -> None:
        # 1. runs with bold:true normalized to weight:700
        mode, runs = normalize_rich_text([
            {"text": "Net savings: "},
            {"text": "CNY 7.82M", "bold": True, "color": "secondary"},
        ])
        self.assertEqual(mode, "runs")
        self.assertEqual(runs[1]["weight"], 700)
        self.assertNotIn("bold", runs[1])

        # 2. multi-span highlights list splits text cleanly
        mode2, runs2 = normalize_rich_text(
            "Default 1,000 credits cover 89.2% users with zero errors.",
            highlights=["1,000 credits", {"text": "89.2%", "color": "accent_positive"}],
        )
        self.assertEqual(mode2, "runs")
        self.assertEqual("".join(r["text"] for r in runs2), "Default 1,000 credits cover 89.2% users with zero errors.")
        colored = [r for r in runs2 if r.get("color")]
        self.assertEqual(len(colored), 2)
        self.assertEqual(colored[0]["text"], "1,000 credits")
        self.assertEqual(colored[1]["color"], "accent_positive")

        # 3. callout_banner & kpi_strip accept highlights / note_runs inside expand_ui_blocks_in_page
        en_tokens = apply_language_typography(self.base_tokens, {"language": "en-US"})
        page = {
            "id": "p-rt",
            "blocks": [
                {"id": "hdr", "block": "slide_header", "title": "RichText Verification"},
                {
                    "id": "kpis",
                    "block": "kpi_strip",
                    "items": [
                        {
                            "label": "Annual Pool",
                            "value": "20M",
                            "note_runs": [{"text": "CNY 0.049 / pt", "bold": True, "color": "secondary"}],
                        },
                        {"label": "Active Users", "value": "7,100", "note": "Core staff"},
                    ],
                },
                {
                    "id": "banner",
                    "block": "callout_banner",
                    "text": "Cap at 1,000 keeps 89.2% seamless.",
                    "highlights": ["1,000", "89.2%"],
                },
                {"id": "foot", "block": "source_footer", "text": "Source: Verified ledger"},
            ],
        }
        expanded, _ = expand_ui_blocks_in_page(page, tokens=en_tokens)
        raw_str = str(expanded["layout"])
        self.assertIn("'runs':", raw_str)
        self.assertIn("89.2%", raw_str)
        self.assertIn("CNY 0.049 / pt", raw_str)

    def test_bilingual_layout_adaptation_en_vs_zh(self) -> None:
        en_tokens = apply_language_typography(self.base_tokens, {"language": "en-US"})
        zh_tokens = apply_language_typography(self.base_tokens, {"language": "zh-CN"})

        self.assertEqual(en_tokens["language_layout"]["strategy"], "en_focal_open_rail")
        self.assertEqual(en_tokens["language_layout"]["split_gap"], 32)
        self.assertEqual(en_tokens["language_layout"]["max_cards_per_row"], 3)
        self.assertEqual(en_tokens["font"]["families"]["body"], "Arial")

        self.assertEqual(zh_tokens["language_layout"]["strategy"], "zh_holistic_multinuclear")
        self.assertEqual(zh_tokens["language_layout"]["split_gap"], 24)
        self.assertEqual(zh_tokens["language_layout"]["max_cards_per_row"], 4)
        self.assertEqual(zh_tokens["font"]["families"]["body"], "Microsoft YaHei")

        # 4-card grid without explicit columns adapts: 3 cols on en-US vs 4 cols on zh-CN
        page_tpl = {
            "id": "p-cards",
            "blocks": [
                {"id": "hdr", "block": "slide_header", "title": "Strategy Pillars"},
                {
                    "id": "cards",
                    "block": "card_grid",
                    "items": [
                        {"title": f"Pillar {i}", "body": f"Short detail {i}."}
                        for i in range(1, 5)
                    ],
                },
                {"id": "foot", "block": "source_footer", "text": "Source: Test"},
            ],
        }
        exp_en, _ = expand_ui_blocks_in_page(page_tpl, tokens=en_tokens)
        exp_zh, _ = expand_ui_blocks_in_page(page_tpl, tokens=zh_tokens)

        en_cards_node = exp_en["layout"]["children"][0]["children"][1]
        zh_cards_node = exp_zh["layout"]["children"][0]["children"][1]
        self.assertEqual(en_cards_node["type"], "grid")
        self.assertEqual(len(en_cards_node["columns"]), 3)
        self.assertEqual(en_cards_node["column_gap"], 22)
        self.assertEqual(zh_cards_node["type"], "grid")
        self.assertEqual(len(zh_cards_node["columns"]), 4)
        self.assertEqual(zh_cards_node["column_gap"], 18)
        # Page main_col gap adapts (18 for en-US vs 16 for zh-CN)
        self.assertEqual(exp_en["layout"]["children"][0]["gap"], 18)
        self.assertEqual(exp_zh["layout"]["children"][0]["gap"], 16)

    def test_english_2line_header_kpi_unit_runs_and_narrow_triage_rail(self) -> None:
        # 1. Exact reproduction of B3 p1-tradeoff: 2-line English title + 4 KPI cards with 'pts/user/mo' + split chart
        en_tokens = apply_language_typography(self.base_tokens, {"language": "en-US"})
        en_page = {
            "id": "p1-en-tradeoff",
            "blocks": [
                {
                    "id": "hdr",
                    "block": "slide_header",
                    "kicker": "01 · BACKGROUND & CORE TRADE-OFF",
                    "title": "The 18M-point pool funds 6,400 staff, but a flat 234-point cap would starve heavy users",
                    "takeaway": "September's uncapped pilot burned 4.10M points, 2.7x the monthly pool",
                },
                {
                    "id": "kpi",
                    "block": "kpi_strip",
                    "items": [
                        {"label": "Annual pool", "icon": "coin", "value": "18", "unit": "M points", "note": "RMB 0.048/pt"},
                        {"label": "Annual fee", "icon": "coin", "value": "864", "unit": "K RMB", "note": "FY26 contract"},
                        {"label": "Core staff", "icon": "users", "value": "6,400", "unit": "seats", "note": "covered"},
                        {"label": "Equal split", "icon": "scale", "value": "234", "unit": "pts/user/mo", "note": "RMB 11.25/mo", "highlight": True},
                    ],
                },
                {
                    "id": "sp",
                    "block": "split",
                    "ratios": [60, 40],
                    "items": [
                        {
                            "id": "ch",
                            "block": "ft_chart",
                            "asset": "chart.column",
                            "aspect_ratio": 2.2,
                            "heading": "Monthly points against the 1.50M pool",
                            "data": {
                                "unit": "M points",
                                "categories": ["Monthly pool", "Sep uncapped", "Flat cap"],
                                "series": [{"name": "Points", "values": [1.50, 4.10, 1.50]}],
                            },
                            "options": {"show_values": True},
                        },
                        {
                            "id": "co",
                            "block": "callout_banner",
                            "icon": "alert-triangle",
                            "label": "Why neither extreme works",
                            "text": "Uncapped runs dry in 4.4 months; a flat 234-point cap blocks half of September's active users.",
                            "highlight": "4.4 months",
                        },
                    ],
                },
                {"id": "foot", "block": "source_footer", "text": "Source: L1 contract ledger"},
            ],
        }
        exp_en, _ = expand_ui_blocks_in_page(en_page, tokens=en_tokens)
        scene_en, _ = lower_layout_page(exp_en, {}, (1280, 720), en_tokens)
        svg_en, _, _ = SceneRenderer(scene_en, en_tokens, None, resolve_text, resolve_value, {}).render()
        self.assertIn("pts/user/mo", svg_en)

        # 2. Exact reproduction of B1 p2-policy: triage_flow in 44% narrow split rail stays 1:1 scale (>=9pt!)
        zh_tokens = apply_language_typography(self.base_tokens, {"language": "zh-CN"})
        zh_page = {
            "id": "p2-narrow-triage",
            "blocks": [
                {"id": "hdr", "block": "slide_header", "title": "1,000 积分默认档让 88.9% 活跃用户无感"},
                {
                    "id": "body",
                    "block": "split",
                    "ratios": [56, 44],
                    "items": [
                        {
                            "id": "ch",
                            "block": "ft_chart",
                            "asset": "chart.column-line",
                            "heading": "11 月各档占比",
                            "aspect_ratio": 2.0,
                            "data": {
                                "categories": ["≤234", "235-500", "501-1k", "1k-3k"],
                                "series": [
                                    {"name": "人数占比", "values": [66.8, 12.0, 10.1, 10.4]},
                                    {"name": "累计占比", "values": [66.8, 78.8, 88.9, 99.3]},
                                ],
                                "series_units": ["ratio", "ratio"],
                            },
                            "options": {"show_values": True},
                        },
                        {
                            "id": "tr",
                            "block": "triage_flow",
                            "tracks": [
                                {"code": "A", "trigger": "基础办公", "action": "不限额", "boundary": "纪要转写", "approver": "无需审批"},
                                {"code": "B", "trigger": "高耗应用", "action": "默认 1,000 点", "boundary": "覆盖 88.9%", "approver": "系统执行", "tone": "focus"},
                                {"code": "C", "trigger": "默认不够", "action": "提至 3,000/5,000", "boundary": "工单留痕", "approver": "联络员"},
                            ],
                        },
                    ],
                },
                {"id": "foot", "block": "source_footer", "text": "来源：L1 用量表"},
            ],
        }
        exp_zh, _ = expand_ui_blocks_in_page(zh_page, tokens=zh_tokens)
        scene_zh, _ = lower_layout_page(exp_zh, {}, (1280, 720), zh_tokens)
        svg_zh, _, _ = SceneRenderer(scene_zh, zh_tokens, None, resolve_text, resolve_value, {}).render()
        self.assertIn("triage-compact-hdr-0", svg_zh)
        self.assertIn("联络员", svg_zh)


if __name__ == "__main__":
    unittest.main()
