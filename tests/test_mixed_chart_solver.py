"""Visibility, geometry and diagnostics for computed mixed chart pages."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts"),
                str(PROJECT / "evaluation/tools")]

import presentation_auto_layout as solver
from train_composition_fit import document


def _line(two=False, **opts):
    series = [dict(name="实际", values=[13, 15, 22, 12])]
    if two:
        series.append(dict(name="目标", values=[16, 13, 19, 16]))
    return dict(id="chart", block="ft_chart", focus_role="focal", asset="chart.line",
                data=dict(categories=["春", "夏", "秋", "冬"], series=series), options=opts)


def _table():
    return dict(id="records", block="evidence_table", focus_role="context",
                columns=["项", "值"], rows=[["甲", "10"], ["乙", "20"]])


def _doc(chart):
    return document(dict(block="auto_layout", id="pair", items=[chart, _table()]), None)


class MixedChartSolverTests(unittest.TestCase):
    def test_chart_keys_follow_actual_legend_and_keep_categories(self):
        for chart, count in [
                (_line(), 0), (_line(True), 2), (_line(True, legend_position="none"), 0),
                (_line(True, chart_style="exec_highlight"), 0),
                (_line(True, chart_style="exec_highlight", legend_position="direct"), 2)]:
            with self.subTest(chart=chart):
                required = dict(solver._required(chart))
                self.assertEqual(sum(k.endswith(".name") for k in required), count)
                self.assertEqual(sum(".categories[" in k for k in required), 4)
        lines = [("", s) for s in ("春", "夏", "秋", "实际", "期次", "收入")]
        chart = _line(True, title="季度经营", x_label="期次", y_label="收入")
        self.assertCountEqual(solver._missing(chart, lines), [
            "chart.options.title", "chart.data.categories[3]", "chart.data.series[1].name"])

    def test_non_legend_series_labels_and_both_axes_remain_mandatory(self):
        for family in ("boxplot", "violin-plot"):
            chart = _line(legend_position="none")
            chart["asset"] = "chart." + family
            del chart["data"]["categories"]
            self.assertEqual(dict(solver._required(chart)), {"chart.data.series[0].name": "实际"})
        combo = _line(True, legend_position="none")
        combo["asset"] = "chart.column-line"
        combo["data"]["series_units"] = ["元", "件"]
        self.assertCountEqual(dict(solver._required(combo)).values(), list("春夏秋冬元件") + ["实际", "目标"])
        heatmap = dict(id="m", block="ft_chart", asset="chart.xy-heatmap",
                       data=dict(x_labels=["甲", "乙"], y_labels=["甲", "乙"], values=[[1, 2], [3, 4]]))
        self.assertEqual(len(solver._missing(heatmap, [("", "甲"), ("", "乙")])), 2)

    def test_nested_chart_policy_does_not_remove_neighboring_fields(self):
        figure = _line(title="季度")
        figure = dict(type="chart", **{k: figure[k] for k in ("data", "asset", "options")})
        child = dict(id="a", block="annotated_figure", heading="经营", figure=figure,
                     annotations_heading="核对", annotations=["留档", dict(label="注意", text="缺报")])
        self.assertCountEqual(dict(solver._required(child)).values(),
                              list("春夏秋冬") + ["季度", "经营", "核对", "留档", "注意", "缺报"])
        native = dict(type="chart", chart_type="column", **figure["data"])
        child["figure"] = native
        self.assertNotIn("实际", dict(solver._required(child)).values())
        native["show_legend"] = True
        self.assertIn("实际", dict(solver._required(child)).values())
        rows = [("", x) for x in ("项", "值", "甲", "10", "乙")]
        self.assertEqual(solver._missing(_table(), rows), ["records.rows[1][1]"])

    def test_risk_coordinates_are_distinct_from_business_impact(self):
        block = dict(id="risk", block="risk_heatmap", risks=[
            dict(id="R1", title="缺货", impact=5, likelihood=4, mitigation="补货")])
        self.assertEqual(dict(solver._required(block)),
                         {"risk.risks[0].title": "缺货", "risk.risks[0].mitigation": "补货"})
        other = dict(id="row", block="risk_mitigation_rows", rows=[dict(risk="缺货", impact="停产", action="补货")])
        self.assertIn("停产", dict(solver._required(other)).values())

    def test_project_anonymous_chart_labels_into_same_coordinate_space(self):
        root = ET.fromstring('''<svg><g id="v" font-size="16" font-family="Arial" text-anchor="middle">
            <g transform="translate(100 0)"><text x="0" y="30">AA</text></g>
            <text transform="scale(2)" x="50" y="15">BB</text>
            <text x="0" y="30">CC</text>
            <text transform="rotate(90 100 30)" x="100" y="30">DD</text>
            <text x="100" y="30" style="opacity:0.0">hidden</text>
            <g id="v--extra"><text x="100" y="30">EE</text></g>
            <g data-pptx-replace-with="table"><text x="100" y="30">FF</text></g>
        </g></svg>''')
        marks, size, _, _, conflicts = solver._read_marks(root, ["v", "v--extra"])
        self.assertEqual([text for _, text in marks["v"]], ["AA", "BB", "CC", "DD", "FF"])
        self.assertEqual(size, 12)
        self.assertEqual(len(conflicts), 1)
        self.assertCountEqual(conflicts[0]["ids"], [mark for mark, _ in marks["v"][:2]])
        from text_measure import measure_text
        self.assertAlmostEqual(conflicts[0]["overlap_px"],
                               measure_text("AA", size=16, family="Arial", include_headroom=False), places=3)

    def test_chart_and_tree_capacity_are_not_data_domain_errors(self):
        for msg, code in (
            ("chart label 'source' exceeds its allocated container", "chart_label_capacity"),
            ("chart legend exceeds width", "chart_label_capacity"),
            ("waterfall comparison label exceeds the plot width", "waterfall_capacity"),
            ("waterfall label '库存' exceeds its column", "waterfall_capacity"),
            ("beeswarm requires a larger plot or fewer samples", "insufficient_space"),
            ("sunburst path labels exceed available callout height", "insufficient_space"),
            ("tree: too many leaves (9) for top_down", "tree_leaf_width"),
            ("lane: 'a' needs more than 2 line(s) at 15.0px within -2px", "insufficient_space"),
        ):
            with self.subTest(reason=msg):
                trial = {}
                solver._failure(trial, msg, "render_validation")
                self.assertEqual((trial["code"], trial["layer"]), (code, "capacity"))
        trial = {}
        solver._failure(trial, "symbol charts need integer counts per symbol_unit, total 1..400", "render_validation")
        self.assertEqual((trial["code"], trial["layer"]), ("symbol_count_domain", "contract"))
        for msg in ("chart axis exceeds the supported numeric range",
                    "violin bandwidth cannot resolve the sampling grid"):
            trial = {}
            solver._failure(trial, msg, "render_validation")
            self.assertEqual((trial["code"], trial["layer"]), ("chart_numeric_domain", "contract"))

    def test_mixed_single_series_is_rendered_without_fake_legend(self):
        doc = _doc(_line(title="季度记录"))
        saved = deepcopy(doc)
        _, report = solver.solve_auto_layout(doc)
        self.assertEqual(doc, saved)
        metrics = report["pages"][0]["metrics"]
        self.assertFalse(metrics["missing_fields"] or metrics["conflicts"])
        self.assertGreaterEqual(metrics["font_min_pt"], 9)
        self.assertLessEqual(metrics["rendered_svg_chars"], 200)

    @staticmethod
    def _ten_stores():
        chart = _line(True)
        chart["data"]["categories"] = [f"第{i}门店销售业绩" for i in range(1, 11)]
        chart["data"]["series"][0]["values"] += [16, 19, 21, 17, 18, 12]
        chart["data"]["series"][1]["values"] += [18, 22, 15, 17, 22, 14]
        return chart

    def test_dense_line_chart_keeps_both_series_and_all_visible_text(self):
        request = _doc(self._ten_stores())
        before = deepcopy(request)
        author, report = solver.solve_auto_layout(request)
        self.assertEqual(request, before)
        blocks = before["pages"][0]["blocks"]
        chart, table = next(b["items"] for b in blocks if b["block"] == "auto_layout")
        pair = next(b for b in author["pages"][0]["blocks"] if b["id"] == "pair")
        self.assertEqual(pair["items"], [chart, table])

        def observe(svg, **_):
            return solver._read_marks(ET.fromstring(svg), ["header", "chart", "records", "source"])

        page = solver.preflight_document(author, page_observer=observe)["pages"][0]
        self.assertTrue(page["valid"])
        marks, minimum, _, lost, conflicts = page["measurement"]
        self.assertFalse(lost or conflicts)
        self.assertGreaterEqual(minimum, 9)
        self.assertLessEqual(page["rendered_svg_chars"], 200)
        metrics = report["pages"][0]["metrics"]
        self.assertFalse(metrics["missing_fields"] or metrics["conflicts"] or metrics["text_box_warnings"])
        # Read actual text independently of the solver's extraction rules.
        data = chart["data"]
        visible = [text for _, text in marks["chart"]]
        for label in data["categories"] + [s["name"] for s in data["series"]]:
            self.assertEqual(visible.count(label), 1)
        self.assertEqual([text for _, text in marks["records"]],
                         table["columns"] + [cell for row in table["rows"] for cell in row])
        for block in blocks:
            if block["block"] in {"slide_header", "source_footer"}:
                rendered = "".join(text for _, text in marks[block["id"]])
                for key in ("title", "takeaway", "text"):
                    if key in block:
                        self.assertIn(block[key], rendered)

    def test_dense_line_chart_rejects_unplaceable_adjacent_labels(self):
        chart = self._ten_stores()
        chart["data"]["categories"] = [
            f"华东第{i}门店（旗舰店及周边卫星店）本季含线上渠道销售业绩" if i <= 4 else f"第{i}门店"
            for i in range(1, 11)
        ]
        with self.assertRaises(solver.AutoLayoutError) as rejected:
            solver.solve_auto_layout(_doc(chart))
        page = rejected.exception.report["pages"][0]
        self.assertEqual(page["copy_floor"]["minimum_excess"], 0)
        self.assertFalse(any(t["valid"] for t in page["trials"]))
        self.assertTrue(any(t["code"] == "chart_label_capacity" and t["layer"] == "capacity"
                            for t in page["trials"]))

    def test_dense_line_chart_cannot_hide_collisions_behind_copy_budget(self):
        # One actual overlap from the single-row render of the original ten stores.
        conflict = {"ids": ["chart#text-7", "chart#text-6"], "overlap_px": 19.6}
        trial = {}
        solver._assess(trial, {
            "valid": True, "warnings": [], "rendered_svg_chars": 113,
            "measurement": {"missing_fields": [], "ellipsis": [], "conflicts": [conflict],
                            "font_min_pt": 12, "body_min_pt": 12},
        })
        self.assertFalse(trial["valid"])
        self.assertEqual((trial["code"], trial["layer"]), ("label_fit", "readability"))


if __name__ == "__main__":
    unittest.main()
