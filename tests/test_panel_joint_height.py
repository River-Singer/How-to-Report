"""Measured height budgets for native RACI, risk and service diagrams."""
from copy import deepcopy
import math
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_v037_blocks import V037_ARCHETYPE_GENERATORS
from report_ppt import TemplateInputError


def _sample(kind) -> dict:
    example = UI_BLOCKS[kind]["example"]
    assert isinstance(example, dict)
    return deepcopy(example)


def _render(spec, width, target=None):
    opts = dict(spec, canvas_width=width)
    if target is not None:
        opts["_joint_height"] = target
    before = deepcopy(opts)
    svg, w, h = V037_ARCHETYPE_GENERATORS[spec["block"]](opts, {})
    if opts != before:
        raise AssertionError("generator mutated intent")
    return ET.fromstring(svg), w, h


def _copy(svg):
    return "".join("".join(s.text or "" for s in svg.findall(".//{*}text")).split())


def _num(element, field):
    return float(element.attrib[field])


class JointPanelTests(unittest.TestCase):
    def test_initial_measurement_also_preserves_cells_and_complete_actions(self):
        for kind in ("risk_heatmap", "service_blueprint"):
            spec = _sample(kind)
            with self.subTest(kind=kind):
                wide = _copy(_render(spec, 1156)[0])
                narrow = _copy(_render(spec, 552)[0])
                self.assertNotIn("…", narrow)
                self.assertEqual(narrow, wide)
        spec = _sample("service_blueprint")
        spec["layers"]["frontstage"][1] = 0
        self.assertIn("0", _copy(_render(spec, 552)[0]))
        spec["layers"]["backstage"].append("新增步骤")
        with self.assertRaisesRegex(TemplateInputError, "backstage"):
            _render(spec, 1156)
        spec = _sample("raci_matrix")
        spec["roles"][0] = "供应商与外部实施团队" * 4
        with self.assertRaisesRegex(TemplateInputError, "roles"):
            _render(spec, 1156)

    def test_initial_risk_coordinates_are_neither_clamped_nor_overlaid(self):
        spec = _sample("risk_heatmap")
        for invalid in (0, 6, 1.5, True):
            spec["risks"][0]["impact"] = invalid
            with self.subTest(impact=invalid), self.assertRaisesRegex(TemplateInputError, "impact"):
                _render(spec, 1156)
        for risk in spec["risks"]:
            risk.update(impact=2, likelihood=2)
        marks = [m for m in _render(spec, 1156)[0].findall(".//{*}circle") if m.get("stroke")]
        self.assertEqual(len(marks), len(spec["risks"]))
        for i, left in enumerate(marks):
            for right in marks[i+1:]:
                distance = math.hypot(*(_num(left, k) - _num(right, k) for k in ("cx", "cy")))
                self.assertGreater(distance, _num(left, "r") + _num(right, "r") + 1.5)
        with self.assertRaisesRegex(TemplateInputError, "grid_size"):
            _render(dict(spec, grid_size=5.1), 1156)

    def test_narrow_risk_register_reserves_each_complete_action_and_releases_spare_height(self):
        from presentation_ui_v037_batch import _panel_measure

        measure = _panel_measure()
        spec = _sample("risk_heatmap")
        spec["risks"][0]["likelihood"] = 4.0
        node, width, height = _render(spec, 552)
        grid, = [r for r in node.findall("./{*}rect") if r.get("stroke-width") == "1.3" and r.get("fill") == "none"]
        side = _num(grid, "width")
        self.assertGreater(side, width * .44)
        self.assertLessEqual(side + 64, height)
        self.assertLess(height, side + 65)
        labels = node.findall("./{*}text")
        for risk in spec["risks"]:
            name, = [e for e in labels if e.text == f"{risk['id']} · {risk['title']}"]
            action, = [e for e in labels if e.text == f"— {risk['mitigation']}"]
            self.assertEqual(_num(name, "x"), _num(action, "x"))
            self.assertGreater(_num(action, "y") - _num(name, "y"), 18)
            for item in (name, action):
                self.assertLessEqual(_num(item, "x") + measure(item.text, 13, False), width - 12)
        wide = _render(spec, 670)[0]
        for risk in spec["risks"]:
            row = f"{risk['id']} · {risk['title']} — {risk['mitigation']}"
            self.assertIn(row, [e.text for e in wide.findall("./{*}text")])

    def test_invalid_height_hints_are_not_treated_as_capacity(self):
        for name in ("service_blueprint", "risk_heatmap", "raci_matrix"):
            for invalid in (True, 0, -1, 224.5, float("inf")):
                with self.subTest(kind=name, height=invalid), self.assertRaises(TemplateInputError):
                    _render(_sample(name), 1160, invalid)

    def test_raci_enlarges_actual_marks_in_focal_slot(self):
        for table_style in ("full_grid_white", "header_solid_grid", "bottom_rule_white"):
            spec = _sample("raci_matrix")
            spec.update(table_style=table_style, _max_height=260)
            spec["tasks"][0]["assignments"] = ["A/R", "C", "I", "I"]
            normal, w0, h0 = _render(spec, 1160)
            svg, w1, h1 = _render(spec, 1160, 249)
            self.assertGreaterEqual(w0 * h1 / w1, 249)
            self.assertLess(w0 * h1 / w1, 250)
            self.assertEqual(h0, h1)
            self.assertLess(w1, w0)
            self.assertEqual(_copy(svg), _copy(normal))
            self.assertEqual(svg.get("data-raci-warnings"), normal.get("data-raci-warnings"))
            for tag, attr in (("circle", "r"), ("text", "font-size")):
                for a, b in zip(normal.findall(f".//{{*}}{tag}"), svg.findall(f".//{{*}}{tag}"), strict=True):
                    self.assertGreater(_num(b, attr) * w0 / w1, _num(a, attr))
            self.assertEqual(_copy(_render(spec, 1160)[0]), _copy(normal))

    def test_raci_must_fit_every_heading_row_and_legend(self):
        spec = _sample("raci_matrix")
        with self.assertRaisesRegex(TemplateInputError, "legend"):
            _render(spec, 612, 249)
        with self.assertRaisesRegex(TemplateInputError, "height"):
            _render(spec, 1160, 211)
        spec["roles"][0] = "供应商与外部实施团队" * 4
        with self.assertRaisesRegex(TemplateInputError, "roles"):
            _render(spec, 1160, 249)
        spec = _sample("raci_matrix")
        spec["tasks"][1]["name"] = "需求、财务合规与平台治理" * 5
        with self.assertRaisesRegex(TemplateInputError, "name"):
            _render(spec, 1160, 249)

    def test_raci_legend_reflows_without_losing_roles_or_compound_keys(self):
        from presentation_ui_v037_batch import _panel_measure

        measure = _panel_measure()
        for compound in (False, True):
            spec = _sample("raci_matrix")
            if compound:
                spec["tasks"][0]["assignments"] = ["A/R", "C", "I", "I"]
            normal, _, h0 = _render(spec, 1160)
            for width in (550, 612, 740):
                with self.subTest(compound=compound, width=width):
                    node, _, height = _render(spec, width)
                    self.assertEqual(_copy(node), _copy(normal))
                    self.assertEqual(node.get("data-raci-warnings"), normal.get("data-raci-warnings"))
                    labels = [e for e in node.findall("./{*}text")
                              if e.get("fill") == "#5A6672" and len(e.text or "") > 1]
                    self.assertEqual(len(labels), 5 if compound else 4)
                    rows = sorted({_num(e, "y") for e in labels})
                    self.assertEqual(len(rows), 1 if compound and width == 740 else 2)
                    self.assertEqual(height - h0, rows[-1] - rows[0])
                    for y in rows:
                        edge = 0
                        for label in [e for e in labels if _num(e, "y") == y]:
                            x = _num(label, "x")
                            self.assertGreaterEqual(x - (50 if label.text == "执行并终责" else 27), edge)
                            self.assertEqual(_num(label, "font-size"), 13)
                            edge = x + measure(label.text, 13, False)
                            self.assertLess(edge, width)
        spec = _sample("raci_matrix")
        spec["roles"][0] = "年度授权项目协调人"
        with self.assertRaisesRegex(TemplateInputError, "roles"):
            _render(spec, 550)

    def test_default_raci_pair_can_use_real_split(self):
        from test_auto_layout_stack_reflow import _pair
        from presentation_auto_layout import solve_auto_layout

        doc = _pair("raci_matrix", "equalised-cartogram", diagram_is_focal=True, floor=.5)
        before = deepcopy(doc)
        author, report = solve_auto_layout(doc)
        self.assertEqual(before, doc)
        plan = report["pages"][0]
        self.assertEqual(plan["choice"]["block"], "split")
        metrics = plan["metrics"]
        self.assertGreaterEqual(metrics["focal_share"], .5)
        self.assertFalse(metrics["missing_fields"] or metrics["conflicts"] or metrics["ellipsis"])
        expansion = plan["chart_expansion"]
        self.assertIsInstance(expansion["selected"], int)
        selected = expansion["attempts"][expansion["selected"]]
        self.assertEqual(selected["outcome"], "improved")
        self.assertEqual(selected["svg_sha256"], metrics["svg_sha256"])
        tiles = selected["tile_growth"]
        self.assertGreater(tiles["side_after_px"], tiles["side_before_px"])
        items = deepcopy(author["pages"][0]["blocks"][1]["items"])
        chart, = [item for item in items if item["id"] == tiles["chart_id"]]
        self.assertEqual(chart.pop("aspect_ratio"), selected["aspect_ratios"][chart["id"]])
        self.assertEqual(items, doc["pages"][0]["blocks"][1]["items"])

    def test_raci_enlargement_is_internal_and_respects_even_matching_locks(self):
        from presentation_ui_blocks import lower_ui_block

        def lower(width=576, height=506, **settings):
            spec = dict(_sample("raci_matrix"), focus_role="focal")
            spec.update(settings)
            before = deepcopy(spec)
            node = lower_ui_block(spec, slot_width=width, slot_height=height)
            self.assertEqual(before, spec)
            return ET.fromstring(node["children"][0]["children"][0]["element"]["svg"])

        auto = lower()
        fixed = lower(canvas_width=556)
        self.assertEqual(_copy(auto), _copy(fixed))
        self.assertEqual(_num(fixed, "width"), 556)
        scale = 556 / _num(auto, "width")
        self.assertGreater(scale, 1)
        self.assertLessEqual(13 * scale, 18)
        self.assertGreater(_num(auto, "height") * scale, _num(fixed, "height"))
        self.assertLessEqual(_num(auto, "height") * scale, 506)
        for lock in ({"canvas_width": 556, "fit_focal": True}, {"canvas_height": 264},
                     {"aspect_ratio": 556 / 264}, {"min_height": 264}, {"max_width": 556}):
            self.assertEqual(ET.tostring(lower(**lock)), ET.tostring(fixed))
        self.assertEqual(ET.tostring(lower(height=265)), ET.tostring(fixed))
        self.assertEqual(ET.tostring(lower(width=1180)), ET.tostring(lower(width=1180, canvas_width=1160)))

    def test_risk_grid_cells_keep_markers_separate_and_inside(self):
        spec = _sample("risk_heatmap")
        normal = _render(spec, 1156)[0]
        svg, _, h = _render(spec, 1156, 256)
        self.assertEqual(h, 256)
        self.assertEqual(_copy(svg), _copy(normal))
        self.assertNotIn("…", _copy(svg))
        grid = [r for r in svg.findall(".//{*}rect") if r.get("stroke-width") == "2"]
        self.assertEqual(len(grid), 25)
        for cell in grid:
            self.assertEqual(_num(cell, "height"), _num(cell, "width"))
        markers = [m for m in svg.findall(".//{*}circle") if m.get("stroke")]
        self.assertEqual(len(markers), len(spec["risks"]))
        for marker, risk in zip(markers, spec["risks"], strict=True):
            cell = grid[5*(5-risk["likelihood"]) + risk["impact"] - 1]
            for axis, size in (("x", "width"), ("y", "height")):
                relative = _num(marker, "c" + axis) - _num(cell, axis)
                self.assertGreaterEqual(min(relative, _num(cell, size) - relative), _num(marker, "r") + 1)

        for risk in spec["risks"]:
            risk.update(likelihood=2, impact=2)
        with self.assertRaisesRegex(TemplateInputError, "cell area"):
            _render(spec, 1156, 256)
        svg = _render(dict(spec, grid_size=3), 1156, 302)[0]
        marks = [m for m in svg.findall(".//{*}circle") if m.get("stroke")]
        self.assertEqual(len(marks), 3)
        for i, left in enumerate(marks):
            for right in marks[i+1:]:
                distance = math.hypot(*(_num(left, k) - _num(right, k) for k in ("cx", "cy")))
                self.assertGreater(distance, _num(left, "r") + _num(right, "r") + 1.5)

    def test_risk_register_rejects_overflow_and_bad_coordinates(self):
        spec = _sample("risk_heatmap")
        spec["risks"] = [dict(id=f"R{i}", title="核实", impact=1+i%5, likelihood=1+i//5)
                         for i in range(10)]
        with self.assertRaisesRegex(TemplateInputError, "height"):
            _render(spec, 1156, 256)
        spec = _sample("risk_heatmap")
        spec["risks"][0]["impact"] = 6
        with self.assertRaisesRegex(TemplateInputError, "impact"):
            _render(spec, 1156, 256)
        spec = _sample("risk_heatmap")
        spec["risks"][0]["mitigation"] = "x" * 400
        with self.assertRaisesRegex(TemplateInputError, "risks"):
            _render(spec, 1156, 256)

    def test_shallow_register_pairs_each_risk_with_its_full_action(self):
        from presentation_ui_v037_batch import _panel_measure

        measure = _panel_measure()
        spec = _sample("risk_heatmap")
        baseline = _render(spec, 1156)[0]
        for style in ("solid_outline_white", "dark_header_body", "top_accent_white"):
            spec["style_variant"] = style
            original = _render(dict(spec, _max_height=257), 1156)[0]
            adjusted = _render(spec, 1156, 256)[0]
            self.assertEqual(_copy(adjusted), _copy(baseline))
            labels = adjusted.findall("./{*}text")
            self.assertEqual([e.text for e in labels], [e.text for e in original.findall("./{*}text")])
            edge = 0
            for risk in spec["risks"]:
                name, = [e for e in labels if e.text == f"{risk['id']} · {risk['title']}"]
                action, = [e for e in labels if e.text == f"— {risk['mitigation']}"]
                self.assertEqual(_num(name, "x"), _num(action, "x"))
                self.assertGreater(_num(name, "x") - edge, 16)
                self.assertGreater(_num(action, "y") - _num(name, "y"), 1.4 * _num(action, "font-size"))
                self.assertEqual(_num(action, "font-size"), 16)
                edge = max(_num(e, "x") + measure(e.text, _num(e, "font-size"), e is name)
                           for e in (name, action))
                self.assertLess(edge, 1156 - 12)
        narrow = _render(spec, 720, 256)[0]
        self.assertEqual(_copy(narrow), _copy(baseline))
        self.assertTrue(any("接口延期 — 提前锁定沙盒联调" in (e.text or "") for e in narrow.findall("./{*}text")))
        del spec["risks"][0]["mitigation"]
        self.assertEqual(_copy(_render(spec, 1156, 256)[0]), _copy(_render(spec, 1156)[0]))

    def test_service_boundaries_have_a_dedicated_gutter(self):
        spec = _sample("service_blueprint")
        normal = _render(spec, 1156)[0]
        svg, _, h = _render(spec, 1156, 256)
        self.assertEqual(h, 256)
        self.assertEqual(_copy(svg), _copy(normal))
        badges = [r for r in svg.findall(".//{*}rect") if r.get("rx") == "4"]
        bodies = [r for r in svg.findall(".//{*}rect") if r.get("rx") == "5"]
        self.assertEqual(len(badges), 2)
        self.assertEqual(len(bodies), 16)
        last_x = max(_num(cell, "x") + _num(cell, "width") for cell in bodies)
        self.assertGreaterEqual(min(_num(tag, "x") for tag in badges) - last_x, 8)
        dark, _, _ = _render(dict(spec, flow_style="dark_header_step"), 1156, 256)
        self.assertEqual(_copy(dark), _copy(normal))
        spec["layers"]["backstage"][-1] = 0
        self.assertIn("0", _copy(_render(spec, 1156, 256)[0]))

    def test_service_overflow_and_invalid_intersections_are_explicit(self):
        spec = _sample("service_blueprint")
        with self.assertRaisesRegex(TemplateInputError, "height"):
            _render(spec, 1156, 160)
        spec["layers"]["frontstage"][0] = "客户用量核验及总部复核升级后的统一责任分解"
        with self.assertRaisesRegex(TemplateInputError, "frontstage"):
            _render(spec, 880, 256)
        spec["layers"]["support_systems"].append("额外字段")
        with self.assertRaisesRegex(TemplateInputError, "support_systems"):
            _render(spec, 1156, 256)
