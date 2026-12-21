"""Content-sized governance, lineage, ladder and trade-off panels in narrow slots."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

from presentation_auto_layout import solve_auto_layout
from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_diagrams import _FORK_QUANTITY
from presentation_ui_styles import CARD_STYLE_VARIANTS
from presentation_ui_v037_batch import _panel_measure
from presentation_ui_v037_blocks import V037_ARCHETYPE_GENERATORS
from report_ppt import TemplateInputError


def _sample(kind):
    example = UI_BLOCKS[kind]["example"]
    assert isinstance(example, dict)
    return deepcopy(example)


def _draw(spec, width):
    original = deepcopy(spec)
    svg, _, _ = V037_ARCHETYPE_GENERATORS[spec["block"]](dict(spec, canvas_width=width), {})
    if original != spec:
        raise AssertionError("mutated input")
    return ET.fromstring(svg)


def _texts(svg):
    return [el.text or "" for el in svg.findall(".//{*}text")]


def _copy(svg):
    return "".join("".join(_texts(svg)).split())


def _intent(kind, asset, relation, focal, first):
    example = SOURCE / "how-to-report/assets/design-system/chart-assets/examples" / f"{asset}.json"
    chart = json.loads(example.read_text(encoding="utf-8"))
    chart.update(block="ft_chart", id="series", focus_role="context" if focal else "focal")
    diagram = _sample(kind)
    diagram.update(id="panel", focus_role="focal" if focal else "context")
    pair = dict(id="body", block="auto_layout", relation=relation,
                items=[diagram, chart] if first else [chart, diagram])
    header = dict(id="head", block="slide_header", title="组合试验", takeaway="检验面板与图表")
    return dict(schema_version="0.1", project_id="panels", revision=1, sources=[], facts={},
                brief=dict(audience="技术验证", palette_id="classic"),
                pages=[dict(id="sample", kind="layout", intent="analysis",
                            blocks=[header, pair], notes="仅作排版回归")])


class PanelReflowTests(unittest.TestCase):
    def test_real_declarative_pairs_fit_without_truncation(self):
        for case in [("governance_escalation", "map-proportional-symbol", "summary_breakdown", False, True),
                     ("data_lineage_flow", "scatterplot", "mechanism_rules", True, True),
                     ("kanban_board", "radar", "claim_evidence", True, False),
                     ("maturity_ladder", "line", "claim_evidence", False, False),
                     ("pros_cons_balance", "flow-map", "cause_effect", False, False)]:
            with self.subTest(kind=case[0]):
                doc = _intent(*case)
                original = deepcopy(doc)
                author, report = solve_auto_layout(doc)
                self.assertEqual(doc, original)
                self.assertEqual([b["id"] for b in author["pages"][0]["blocks"][1]["items"]],
                                 [b["id"] for b in doc["pages"][0]["blocks"][1]["items"]])
                plan = report["pages"][0]
                metrics = plan["metrics"]
                for name in ("ellipsis", "missing_fields", "conflicts", "text_box_warnings"):
                    self.assertFalse(metrics[name])
                self.assertLessEqual(metrics["rendered_svg_chars"], 200)
                self.assertGreaterEqual(metrics["font_min_pt"], 9)
                self.assertGreaterEqual(metrics["body_min_pt"], 12)
                self.assertLessEqual(max(metrics["unused_inner"]), .450001)
                self.assertTrue(all(row["status"] == "passed" for row in metrics["quality_checks"]))

    def test_all_styles_preserve_content_and_type(self):
        measure = _panel_measure()
        for kind, width in [("governance_escalation", 552), ("data_lineage_flow", 638),
                            ("maturity_ladder", 470), ("pros_cons_balance", 437), ("kanban_board", 556)]:
            spec = _sample(kind)
            wide = _copy(_draw(spec, 1120))
            self.assertNotIn("…", wide)
            for skin in CARD_STYLE_VARIANTS:
                with self.subTest(kind=kind, skin=skin):
                    svg = _draw(dict(spec, style_variant=skin), width)
                    self.assertEqual(_copy(svg), wide)
                    for label in svg.findall(".//{*}text"):
                        size = float(label.attrib["font-size"])
                        self.assertGreaterEqual(size, 13)
                        w = measure(label.text or "", size, label.get("font-weight") == "700")
                        pos = {"middle": .5, "end": 1}.get(label.get("text-anchor", ""), 0)
                        left = float(label.attrib["x"]) - pos * w
                        self.assertGreaterEqual(left, 0)
                        self.assertLessEqual(left + w, width)
                        baseline = float(label.attrib["y"])
                        self.assertGreaterEqual(baseline, size)
                        self.assertLessEqual(baseline + size * .25, float(svg.attrib["height"]))

    def test_tier_width_and_quantity_boundaries(self):
        self.assertIsNotNone(_FORK_QUANTITY.fullmatch("1,000 点"))
        self.assertIsNotNone(_FORK_QUANTITY.fullmatch("0.5 万点"))
        for invalid in ("1.23", "3点5", "12点三", "0点零"):
            self.assertIsNone(_FORK_QUANTITY.search(invalid))
        spec = _sample("governance_escalation")
        svg = _draw(spec, 552)
        self.assertTrue(any("1,000 点" in s for s in _texts(svg)))
        self.assertTrue(any("3 工作日" in s for s in _texts(svg)))
        self.assertEqual(len(svg.findall(".//{*}polyline")), 3)
        badges = [el for el in svg.findall(".//{*}rect") if el.get("rx") == "12"]
        self.assertEqual(len(badges), 4)
        for a, b in zip(badges, badges[1:]):
            self.assertGreater(float(a.attrib["y"]), float(b.attrib["y"]))
        # Optional fields may be absent. Numeric zero is a real threshold.
        spec.pop("review_loop")
        spec["levels"][0].pop("sla")
        spec["levels"][1]["threshold"] = 0
        self.assertIn("0", _texts(_draw(spec, 552)))
        spec["levels"][2]["tier"] = "末级会签" * 10
        with self.assertRaisesRegex(TemplateInputError, "tier"):
            _draw(spec, 552)

    def test_ladder_retains_complete_single_line_when_measured_frame_fits(self):
        spec = _sample("maturity_ladder")
        lines = _texts(_draw(spec, 638))
        self.assertIn("分级限额与表单统一", lines)
        self.assertIn("80%阈值与次月回收", lines)
        self.assertEqual(len(lines), 10)
        self.assertGreater(len(_texts(_draw(spec, 470))), len(lines))

    def test_kanban_count_owner_and_last_card_are_preserved(self):
        spec = _sample("kanban_board")
        spec["columns"][0]["cards"] = [f"核验第{i}批" for i in range(1, 7)]
        spec["columns"][0]["wip_limit"] = 0
        spec["columns"][2]["cards"][0]["owner"] = "内部质量监控负责人"
        svg = _draw(spec, 560)
        copy = _copy(svg)
        self.assertIn("(6/0)", copy)
        self.assertIn("核验第6批", copy)
        self.assertIn("内部质量监控负责人", copy)
        self.assertNotIn("…", copy)
        with self.assertRaisesRegex(TemplateInputError, "height"):
            _draw(dict(spec, _max_height=320), 560)
        spec["columns"][0]["cards"].extend(["第7批", "第8批"])
        with self.assertRaisesRegex(TemplateInputError, "8 cards"):
            _draw(spec, 1180)

    def test_kanban_capacity_tracks_long_titles_and_owners_at_fixed_width(self):
        spec = _sample("kanban_board")
        spec["columns"][0]["cards"] = [
            {"title": "统一供应商月度核查与季度补录", "owner": "材料台账维护与复核团队"}
        ] * 5
        with self.assertRaisesRegex(TemplateInputError, "complete titles and owners"):
            _draw(spec, 570)
        self.assertEqual(_copy(_draw(spec, 1180)).count("材料台账维护与复核团队"), 5)

    def test_lineage_keeps_wire_gaps_and_all_subtitles(self):
        spec = _sample("data_lineage_flow")
        svg = _draw(spec, 638)
        columns = [r for r in svg.findall(".//{*}rect") if r.get("stroke-dasharray")]
        self.assertEqual(len(columns), 3)
        widths = [float(c.attrib["width"]) for c in columns]
        self.assertGreater(widths[1], max(widths[0], widths[2]))
        for a, b in zip(columns, columns[1:]):
            gap = float(b.attrib["x"]) - float(a.attrib["x"]) - float(a.attrib["width"])
            self.assertAlmostEqual(gap, 64, delta=.11)
        self.assertEqual(len(svg.findall(".//{*}path")), len(spec["links"]))
        self.assertIn("配额监控与预警引擎", _texts(svg))
        spec["layers"][0]["nodes"][0]["detail"] = spec["layers"][0]["nodes"][0].pop("sub")
        self.assertIn("日度明细", _texts(_draw(spec, 638)))
        with self.assertRaisesRegex(TemplateInputError, "layers"):
            _draw(spec, 450)
        spec["links"][0]["to"] = "absent"
        with self.assertRaisesRegex(TemplateInputError, "endpoints"):
            _draw(spec, 1120)

    def test_reverse_lineage_arrows_stay_outside_the_target_card(self):
        spec = _sample("data_lineage_flow")
        spec["layers"][0]["nodes"][0]["id"] = 0
        spec["links"] = [{"from": "m1", "to": 0}, {"from": "s3", "to": 0}]
        for width in (638, 1120):
            with self.subTest(width=width):
                root = _draw(spec, width)
                left, middle, _ = [r for r in root.findall("./{*}rect") if r.get("stroke-dasharray")]
                edge = float(left.attrib["x"]) + float(left.attrib["width"]) - 12
                reverse, same = root.findall("./{*}path")
                self.assertAlmostEqual(float(reverse.attrib["d"].split()[1]),
                                       float(middle.attrib["x"]) + 12, delta=.11)
                self.assertAlmostEqual(float(same.attrib["d"].split()[1]), edge, delta=.11)
                heads = root.findall("./{*}polygon")
                self.assertEqual(len(heads), 2)
                for head in heads:
                    tip, a, b = (float(pair.split(",")[0]) for pair in head.attrib["points"].split())
                    self.assertAlmostEqual(tip, edge, delta=.11)
                    self.assertGreater(min(a, b), edge)

    def test_malformed_panel_entries_fail_with_field_context(self):
        for kind, key in (("governance_escalation", "levels"), ("maturity_ladder", "levels"),
                          ("kanban_board", "columns"), ("data_lineage_flow", "layers"),
                          ("data_lineage_flow", "links")):
            spec = _sample(kind)
            spec[key][0] = None
            with self.subTest(kind=kind, field=key), self.assertRaisesRegex(TemplateInputError, key):
                _draw(spec, 1120)
        spec = _sample("data_lineage_flow")
        spec["layers"][1]["nodes"][0] = None
        with self.assertRaisesRegex(TemplateInputError, "nodes"):
            _draw(spec, 1120)

    def test_traits_and_tradeoff_items_do_not_fall_off_the_bottom(self):
        spec = _sample("maturity_ladder")
        first = spec["levels"][0]
        first["traits"] = ["核验口径", "复核前一阶段凭证", "归档"]
        svg = _draw(spec, 470)
        self.assertIn("·核验口径·复核前一阶段凭证·归档", _copy(svg))
        first["traits"].append("补充证据")
        with self.assertRaisesRegex(TemplateInputError, "traits"):
            _draw(spec, 470)
        sides = _sample("pros_cons_balance")
        sides["pros"] = [{"text": "北区原始凭证已于周五核验"}, "留档", "票据 12 份", "批次 2", "补齐备注"]
        svg = _draw(sides, 450)
        self.assertIn("补齐备注", _copy(svg))
        self.assertEqual(len(svg.findall(".//{*}circle")), 7)
        for field in ("pros", "cons"):
            with self.assertRaisesRegex(TemplateInputError, field):
                _draw(dict(sides, **{field: ["核验"] * 6}), 1120)
        with self.assertRaisesRegex(TemplateInputError, "height"):
            _draw(dict(sides, _max_height=190), 450)

    def test_excess_and_unbreakable_text_are_rejected(self):
        for kind, path in (("maturity_ladder", "detail"), ("governance_escalation", "role")):
            spec = _sample(kind)
            spec["levels"][0][path] = "完整字段" * 40
            with self.assertRaisesRegex(TemplateInputError, path):
                _draw(spec, 536)
        with self.assertRaisesRegex(TemplateInputError, "cons"):
            _draw(dict(_sample("pros_cons_balance"), cons=["M" * 120]), 540)
