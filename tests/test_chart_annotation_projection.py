"""Independent read-back of chart annotation identity, axes and editable geometry."""
from __future__ import annotations

from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import test_chart_spatial_fit as geometry


charts = geometry.charts
error = geometry.TemplateInputError
scripts = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"


def _category(*values, **fields):
    return {
        "categories": list("甲乙丙丁"[:len(values[0])]),
        "series": [{"name": name, "values": row} for name, row in zip(("本金", "收益"), values)],
        **fields,
    }


def _parts(root, part, index=None):
    return [n for n in root if n.get("data-htr-chart-part") == part and (
        index is None or n.get("data-htr-chart-index") == str(index))]


def _label(root, part, index):
    return "".join("".join(t.text.split()) for t in _parts(root, part, index))


def _line_crosses_box(line, box):
    x, y, u, v = geometry.numbers(line, "x1 y1 x2 y2")
    if max(x, u) < box[0] or min(x, u) > box[2] or max(y, v) < box[1] or min(y, v) > box[3]:
        return False
    # Separating axes of a closed axis-aligned box and a segment.
    side = [(a - x) * (v - y) - (b - y) * (u - x) for a, b in geometry.corners(box)]
    return min(side) <= 0 <= max(side)


class AnnotationProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        geometry.SpatialFitTests.setUpClass()
        cls.fixture = geometry.SpatialFitTests()

    def render(self, key, data, w=640, h=340, **options):
        item = {"id": "chart", "type": "chart", "asset": "chart." + key, "frame": [3, 5, w, h],
                "options": options, "data": data}
        before = deepcopy(item)
        root = charts.render_chart_asset(self.fixture.renderer, item)
        self.assertEqual(item, before)
        self.fixture.assert_text_clear(root)
        for t in geometry.elements(root, "text"):
            self.assertGreaterEqual(float(t.get("font-size")), 12)
            x, y, u, v = box = geometry.text_bounds(t)
            self.assertGreaterEqual(min(x - 3, y - 5, w + 3 - u, h + 5 - v), -.1, t.text)
            for line in _parts(root, "reference-line"):
                self.assertFalse(_line_crosses_box(line, box), t.text)
        for i, _ in enumerate(data.get("reference_lines", [])):
            self.assertTrue(_label(root, "reference-label", i))
            key, = _parts(root, "reference-key", i)
            lines = _parts(root, "reference-line", i)
            self.assertTrue(lines)
            halos = _parts(root, "reference-halo", i)
            self.assertEqual(len(halos), len(lines))
            for line, halo in zip(lines, halos):
                for attr in ("stroke", "stroke-dasharray", "stroke-width"):
                    self.assertEqual(line.get(attr), key.get(attr))
                self.assertEqual(halo.get("stroke-dasharray"), key.get("stroke-dasharray"))
                self.assertEqual(halo.get("stroke"), "#FFFFFF")
                self.assertGreater(float(halo.get("stroke-width")), float(line.get("stroke-width")))
        return root

    def test_four_complete_formula_values_in_narrow_columns_and_radar(self):
        formulas = [{"op": op, "label": "同口径观测数值"} for op in ("sum", "mean", "min", "max")]
        data = _category([25, 40, 30, 55], formulas=formulas)
        for key in ("column", "radar", "gridplot"):
            with self.subTest(chart=key):
                root = self.render(key, data, 385, 260)
                meaning = [("总和", "150"), ("平均", "37.5"), ("最小", "25"), ("最大", "55")]
                for i, (op, expected) in enumerate(meaning):
                    self.assertEqual(_label(root, "formula", i), op + "同口径观测数值:" + expected)
                labels = [t for t in geometry.elements(root, "text") if t.text == "甲"]
                if key == "radar":
                    bottom = max(float(n.get("y")) + float(n.get("height"))
                                 for n in geometry.elements(root, "rect") if n.get("rx"))
                    self.assertGreaterEqual(geometry.text_bounds(labels[0])[1] - bottom, 8 - .01)
        with self.assertRaisesRegex(error, "allocated container"):
            self.render("column", _category([1, 2], formulas=[{"op": "sum", "label": "币" * 30}]), 300, 300)
        with self.assertRaisesRegex(error, "plot too short"):
            self.render("column", data, 300, 140)

    def test_header_and_legend_space_remain_exclusive(self):
        data = _category([10, 20, 30], [11, 21, 31], formulas=[{"op": "max", "label": "峰值"}],
                         reference_lines=[{"kind": "target", "value": 18}, {"kind": "median"}])
        for pos in ("top", "bottom", "right", "direct", "none"):
            with self.subTest(legend=pos):
                root = self.render("paired-column", data, 578, 395, title="分区对照", x_label="区域",
                                   y_label="读数", note="保留图注", legend_position=pos, scenario="plan")
                text = {t.text for t in geometry.elements(root, "text")}
                self.assertTrue({"分区对照", "区域", "读数", "[PL]", "保留图注", "目标 18"} <= text)
                self.assertEqual(_label(root, "reference-label", 1), "本金中位数20.0")
                self.assertEqual("本金" in text, pos != "none")

    def test_coincident_positions_preserve_both_labels_and_distinct_keys(self):
        data = _category([10, 20, 30], reference_lines=[
            {"kind": "target", "value": 20, "label": "口径"},
            {"kind": "average", "label": "口径"}, {"kind": "median"}, {"kind": "target", "value": 60}])
        root = self.render("column", data)
        bars = geometry.elements(root, "rect")
        center = float(bars[1].get("y"))
        self.assertEqual(len({n.get("stroke-dasharray") for n in _parts(root, "reference-key")}), 4)
        self.assertEqual([_label(root, "reference-label", i) for i in range(4)],
                         ["目标口径20", "均值口径20.0", "中位数20.0", "目标60"])
        lines = [_parts(root, "reference-line", i)[0] for i in range(4)]
        for line in lines[:3]:
            self.assertAlmostEqual(float(line.get("y1")), center)
        for i in (0, 1):
            self.assertAlmostEqual(float(lines[i].get("x2")), float(lines[i + 1].get("x1")))
        y_axis = geometry.elements(root, "line")[1]
        self.assertAlmostEqual(float(lines[3].get("y1")), float(y_axis.get("y1")))
        data["reference_lines"][0]["value"] += .0001
        with self.assertRaisesRegex(error, "distinguishable"):
            self.render("column", data)

    def test_oblique_cropping_keeps_the_true_line_and_observed_support(self):
        # y = .3 x + .3. The far end intersects the top before the last observation.
        data = {"series": [{"name": "样本", "points": [[0, 0], [1, 1], [2, 1], [3, 1]]}],
                "reference_lines": [{"kind": "linear_trend"}]}
        root = self.render("scatterplot", data)
        pts = [geometry.numbers(n, "cx cy") for n in geometry.elements(root, "circle")]
        (x0, y0), (x1, y1) = pts[:2]
        line, = _parts(root, "reference-line")
        xs, ys, xe, ye = geometry.numbers(line, "x1 y1 x2 y2")
        self.assertLess(xe, pts[-1][0])
        self.assertAlmostEqual(ye, float(geometry.elements(root, "line")[1].get("y1")))
        for px, py in ((xs, ys), (xe, ye)):
            self.assertAlmostEqual((py - y0) / (y1 - y0), .3 + .3 * (px - x0) / (x1 - x0))
        data["series"][0]["points"] = [[0, 5], [1, 5], [2, 5]]
        root = self.render("scatterplot", data)
        self.assertIn("R²未定义", _label(root, "reference-label", 0))
        for n in _parts(root, "reference-line"):
            self.assertEqual(n.get("y1"), n.get("y2"))

    def test_sort_and_group_offsets_use_displayed_mark_centres(self):
        for key in ("ordered-bar", "ordered-column", "paired-bar", "paired-column"):
            ordered = key.startswith("ordered-")
            data = (_category([20, 40, 10, 30]) if ordered else _category([2, 5, 8], [20, 15, 10]))
            data["reference_lines"] = [{"kind": "linear_trend", "series": 0 if ordered else 1}]
            root = self.render(key, data)
            self.assertIn("序号", _label(root, "reference-label", 0))
            # Horizontal bars draw the legend first; vertical bars draw it last.
            bars = [n for n in geometry.elements(root, "rect") if float(n.get("width")) > 16]
            self.assertEqual(len(bars), 4 if ordered else 6)
            start, end = bars[0 if ordered else 3], bars[-1]
            rule, = _parts(root, "reference-line")
            for i, bar in enumerate((start, end), 1):
                x, y, w, h = geometry.numbers(bar, "x y width height")
                a, b = (x + w, y + h / 2) if key.endswith("bar") else (x + w / 2, y)
                self.assertAlmostEqual(float(rule.get(f"x{i}")), a, msg=key)
                self.assertAlmostEqual(float(rule.get(f"y{i}")), b, msg=key)

    def test_offset_observations_ticks_and_ols_share_a_decimal_projection(self):
        from fractions import Fraction
        signals = [
            "[0.1,0.2,0.4]",
            "[1000000000000000.1,1000000000000000.2,1000000000000000.4]",
            "[10000000000000001,10000000000000002,10000000000000004]",
        ]
        for raw in signals:
            for sign in (-1, 1):
                for col, anchor in enumerate(("middle", "end")):
                    with self.subTest(signal=raw, sign=sign, col=col):
                        values = [sign * k for k in json.loads(raw)]
                        points = [[x, y] if col == 0 else [y, x] for x, y in zip(values, [1, 2, 4])]
                        data = {"series": [{"name": "甲", "points": points}]}
                        for trend in (False, True):
                            if trend:
                                data["reference_lines"] = [{"kind": "linear_trend"}]
                            root = self.render("scatterplot", data, 1184, 510)
                            p, q, r = [geometry.numbers(n, "cx cy") for n in geometry.elements(root, "circle")]
                            self.assertAlmostEqual(q[col], p[col] + (r[col] - p[col]) / 3)
                            for line in _parts(root, "reference-line"):
                                a, b, u, v = geometry.numbers(line, "x1 y1 x2 y2")
                                for x, y in ((a, b), (u, v)):
                                    self.assertAlmostEqual((x - p[0]) / (r[0] - p[0]), (y - p[1]) / (r[1] - p[1]))
                            first, last = (Fraction(str(v)) for v in (values[0], values[-1]))
                            for n in geometry.elements(root, "text"):
                                if n.get("data-htr-chart-part") or n.get("text-anchor") != anchor:
                                    continue
                                expected = float((Fraction(n.text) - first) / (last - first))
                                x, y, size = geometry.numbers(n, "x y font-size")
                                pos = x if col == 0 else y - size * .3
                                self.assertAlmostEqual((pos - p[col]) / (r[col] - p[col]), expected)

    def test_fractional_centre_must_not_collapse_onto_an_endpoint(self):
        values = json.loads("[1000000000000000.1,1000000000000000.2]")
        for key in ("scatterplot", "histogram", "boxplot", "violin-plot", "parallel-coordinates"):
            with self.subTest(key=key):
                data = {"series": [{"name": "甲", "values": values * 2}],
                        "reference_lines": [{"kind": "average"}, {"kind": "median"}]}
                if key == "scatterplot":
                    data["series"] = [{"name": "甲", "points": [[0, values[0]], [1, values[1]]]}]
                if key == "parallel-coordinates":
                    data["categories"] = list("甲乙丙丁")
                root = self.render(key, data, 1184, 510)
                lines = geometry.elements(root, "line")
                if key == "histogram":
                    start, stop = geometry.numbers(lines[0], "x1 x2")
                else:
                    start, stop = geometry.numbers(lines[0 if key == "parallel-coordinates" else 1], "y1 y2")
                for i in (0, 1):
                    self.assertIn("1000000000000000.15", _label(root, "reference-label", i))
                    for rule in _parts(root, "reference-line", i):
                        self.assertAlmostEqual(float(rule.get("x1" if key == "histogram" else "y1")),
                                               (start + stop) / 2)
        data = {"series": [{"name": "甲", "points": [[0, -(10**308)], [1, 10**308]]}]}
        with self.assertRaisesRegex(error, "numeric range"):
            self.render("scatterplot", data)

    def test_dual_axis_projection_and_total_guard(self):
        data = _category([10, 20, 30], [.1, .5, 1], series_units=["元", "比例"],
                         reference_lines=[{"kind": "target", "value": 10},
                                          {"kind": "target", "value": .75, "series": 1}])
        root = self.render("column-line", data)
        self.assertTrue({"左轴 本金", "右轴 收益"} <= {t.text for t in geometry.elements(root, "text")})
        bottom = float(geometry.elements(root, "line")[0].get("y1"))
        top = float(geometry.elements(root, "line")[1].get("y1"))
        for i, (fraction, expected) in enumerate(((1 / 3, "左轴目标10元"), (.75, "右轴目标0.75比例"))):
            self.assertEqual(_label(root, "reference-label", i), expected)
            self.assertAlmostEqual(float(_parts(root, "reference-line", i)[0].get("y1")),
                                   bottom - fraction * (bottom - top))
        data["reference_lines"][0]["series"] = "total"
        data["series_units"] = ["元", "元"]
        with self.assertRaisesRegex(error, "across two axes"):
            self.render("column-line", data)
        data["reference_lines"] = [{"kind": "linear_trend", "series": "total"}]
        with self.assertRaisesRegex(error, "across two axes"):
            self.render("column-line", data)

    def test_explicit_total_trend_expands_grouped_axis_without_moving_zero(self):
        for key in ("paired-column", "paired-bar"):
            for sign in (-1, 1):
                with self.subTest(chart=key, sign=sign):
                    data = _category([sign * x for x in (100, 110, 120)], [sign * x for x in (90, 100, 110)],
                                     reference_lines=[{"kind": "linear_trend", "series": "total"}])
                    root = self.render(key, data, 900, 420)
                    self.assertIn("系列合计", _label(root, "reference-label", 0))
                    horizontal = key == "paired-bar"
                    axis = geometry.elements(root, "line")[0 if horizontal else 1]
                    origin, outer = geometry.numbers(axis, "x1 x2" if horizontal else "y2 y1")
                    if sign < 0:
                        origin, outer = outer, origin
                    step = (outer - origin) / 230
                    rule, = _parts(root, "reference-line")
                    start, end = geometry.numbers(rule, "x1 x2" if horizontal else "y1 y2")
                    self.assertAlmostEqual(start, origin + 190 * step)
                    self.assertAlmostEqual(end, outer)
                    bars = [r for r in geometry.elements(root, "rect") if float(r.get("width")) > 16]
                    self.assertEqual(len(bars), 6)
                    for bar, value in zip(bars, (100, 110, 120, 90, 100, 110)):
                        low, length = geometry.numbers(bar, "x width" if horizontal else "y height")
                        self.assertAlmostEqual(low, min(origin, origin + step * value))
                        self.assertAlmostEqual(length, abs(step) * value)

    def test_same_looking_names_retain_source_conditions_and_repetitions(self):
        data = _category([10, 20, 30], [5, 4, 3], formulas=[
            {"op": "sum", "label": "合 计"},
            {"op": "mean", "label": "合·计"},
            {"op": "diff", "label": "合计", "from": "甲", "to": "乙", "series": 1},
            {"op": "diff", "label": "合计", "from": "甲", "to": "乙", "series": 1}],
            reference_lines=[{"kind": "average"}, {"kind": "target", "value": 19},
                             {"kind": "target", "value": 20, "series": 0}])
        data["series"][0]["name"] = "Ａ"
        data["series"][1]["name"] = "a"
        root = self.render("stacked-column-bar", data, 1184, 510)
        self.assertEqual(_label(root, "formula", 0), "系列合计·总和合计:72")
        self.assertEqual(_label(root, "formula", 1), "系列1Ａ·平均合·计:20.0")
        for i in (2, 3):
            self.assertEqual(_label(root, "formula", i), f"#{i + 1}系列2a·差额·甲→乙合计:-1")
        self.assertEqual(_label(root, "reference-label", 0), "系列1Ａ均值20.0")
        self.assertEqual(_label(root, "reference-label", 1), "目标19")
        self.assertEqual(_label(root, "reference-label", 2), "系列1Ａ目标20")

    def test_collinear_trends_share_only_the_common_observed_interval(self):
        # Each series has its own x support. Both describe y=2x+1.
        data = {"series": [{"name": "甲", "points": [[0, 1], [2, 5], [4, 9]]},
                           {"name": "乙", "points": [[1, 3], [3, 7], [5, 11]]}],
                "reference_lines": [{"kind": "linear_trend", "series": i} for i in (0, 1)]}
        root = self.render("scatterplot", data, 900, 400)
        points = [geometry.numbers(n, "cx cy") for n in geometry.elements(root, "circle")]
        first, last = points[0], points[-1]
        spans = []
        for i in (0, 1):
            for n in _parts(root, "reference-line", i):
                x, y, u, v = geometry.numbers(n, "x1 y1 x2 y2")
                spans.append((x, u))
                self.assertGreaterEqual(x, points[i * 3][0])
                self.assertLessEqual(u, points[i * 3 + 2][0])
                for a, b in ((x, y), (u, v)):
                    self.assertAlmostEqual((a - first[0]) / (last[0] - first[0]),
                                           (b - first[1]) / (last[1] - first[1]))
        for (x, u), (y, v) in combinations(spans, 2):
            self.assertLessEqual(min(u, v) - max(x, y), .001)
        for point in data["series"][1]["points"]:
            point[1] += .001
        with self.assertRaisesRegex(error, "distinguishable"):
            self.render("scatterplot", data, 900, 400)

    def test_transformed_axes_decline_raw_references_and_keep_formulas_explicit(self):
        for key in ("bump", "streamgraph", "spine", "population-pyramid", "proportional-stacked-bar", "marimekko"):
            with self.subTest(key=key):
                data = _category([10, 20, 30], [30, 15, 5], formulas=[{"op": "mean", "label": "观察量"}])
                root = self.render(key, data, 900, 440)
                self.assertEqual(_label(root, "formula", 0), "本金原值观察量:20.0")
                data["reference_lines"] = [{"kind": "average"}]
                with self.assertRaisesRegex(error, "unsupported reference line"):
                    self.render(key, data, 900, 440)

    def test_native_dashes_and_text_are_preserved_with_equal_gaps(self):
        import ppt_runtime
        from presentation_compiler import build_project
        data = _category([4, 4, 4, 4], formulas=[{"op": "sum", "label": "记录合计"}],
                         reference_lines=[{"kind": "linear_trend"}, {"kind": "average"},
                                          {"kind": "median"}, {"kind": "target", "value": 4}])
        with tempfile.TemporaryDirectory() as td:
            out, pptx = Path(td) / "built", Path(td) / "native.pptx"
            build_project(charts.chart_story("line", data), out, geometry_policy="computed")
            self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(out, pptx, out / "tokens.json")["status"], "pass")
            with ZipFile(pptx) as deck:
                slide = ET.fromstring(deck.read("ppt/slides/slide1.xml"))
        self.assertFalse(slide.findall(".//{*}pic"))
        text = "".join("".join(n.text.split()) for n in slide.findall(".//{*}t") if n.text)
        for s in ("记录合计:16", "均值4.0", "中位数4.0", "目标4", "R²未定义"):
            self.assertIn(s, text)
        patterns = []
        for line in slide.findall(".//{*}ln"):
            dash = line.find("{*}custDash/{*}ds")
            if dash is None:
                continue
            self.assertEqual(line.get("cap"), "flat")
            width = int(line.get("w"))
            patterns.append((width, int(dash.get("d")) * width, int(dash.get("sp")) * width))
        keys = patterns[:4]
        self.assertEqual(len(set(keys)), 4)
        self.assertEqual(set(patterns[5::2]), set(keys))
        for halo, ink in zip(patterns[4::2], patterns[5::2], strict=True):
            self.assertGreater(halo[0], ink[0])
            self.assertEqual(halo[1:], ink[1:])

    def test_sample_values_use_the_original_distribution_axis(self):
        for key in charts.SAMPLES:
            with self.subTest(key=key):
                data = {"series": [{"name": "样本", "values": [2, 4, 6, 8]}],
                        "reference_lines": [{"kind": "average"}]}
                root = self.render(key, data)
                for n in _parts(root, "reference-line"):
                    if key in {"boxplot", "violin-plot"}:
                        axis = geometry.elements(root, "line")[1]
                        start, end = geometry.numbers(axis, "y1 y2")
                        self.assertAlmostEqual(float(n.get("y1")), (start + end) / 2)
                    else:
                        axis = geometry.elements(root, "line")[0]
                        start, end = geometry.numbers(axis, "x1 x2")
                        self.assertAlmostEqual(float(n.get("x1")), (start + end) / 2)
                data["reference_lines"] = [{"kind": "target", "value": 100}]
                with self.assertRaisesRegex(error, "sample domain"):
                    self.render(key, data)

    def test_discovery_schema_and_renderer_agree_on_supported_kinds(self):
        import jsonschema
        source = charts.VOCABULARY.parent / "chart-assets/catalog.json"
        snapshot = {row["id"]: row for row in json.loads(source.read_text(encoding="utf8"))["assets"]}
        result = subprocess.run([sys.executable, "-X", "utf8", str(scripts / "report_engine.py"),
                                 "discover", "--charts"], check=True, capture_output=True, encoding="utf8")
        index = {row["id"]: row for row in json.loads(result.stdout)["charts"]}
        for row in charts.chart_assets():
            key = row["id"].removeprefix("chart.")
            kinds = row["reference_line_kinds"]
            self.assertEqual(kinds, index[row["id"]]["reference_line_kinds"])
            self.assertEqual("reference_lines" in row["thinkcell_features"], bool(kinds))
            self.assertEqual("ols_linear_trend" in row["thinkcell_features"], "linear_trend" in kinds)
            detail = charts.describe_chart_asset(key)
            if row["family"] in {"category", "xy", "samples", "ranges"}:
                for field in ("data_schema", "limitations"):
                    self.assertEqual(snapshot[row["id"]][field], detail[field], key)
            data = detail["example"]["data"]
            schema = jsonschema.Draft202012Validator(row["data_schema"])
            if "formulas" in row["thinkcell_features"]:
                data["formulas"] = [{"op": "mean", "series": 0, "label": "平均"}]
                schema.validate(data)
            for kind in ("average", "median", "target", "linear_trend"):
                with self.subTest(asset=key, kind=kind):
                    line = {"kind": kind, "series": 0}
                    if kind == "target":
                        line["value"] = 5
                    data["reference_lines"] = [line]
                    self.assertEqual(schema.is_valid(data), kind in kinds)
                    if kind in kinds:
                        self.render(key, data, 1184, 510)
                    else:
                        with self.assertRaises(error):
                            charts.instantiate_chart_asset(key, data)
        for field in ("reference_lines", "formulas"):
            with self.assertRaisesRegex(error, "unsupported placement"):
                charts.instantiate_chart_asset("column", _category([1, 2]), {field: []})
