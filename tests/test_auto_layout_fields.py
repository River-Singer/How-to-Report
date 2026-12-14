"""Source literals and scoped text marks in the computed auto-layout preflight."""
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src/shared/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"))

from presentation_auto_layout import _copy_floor, _missing, _required


def body(**fields):
    return dict(id="folder.summary.4--k2-val", **fields)


def local(block, pairs):
    return [(block["id"] + "--" + name, text) for name, text in pairs]


class VisibleFieldTests(unittest.TestCase):
    def test_raw_chart_options_and_data_options_have_different_roles(self):
        ask = body(block="decision_ask", decisions=[{"priority": "p0", "topic": "取舍", "options": ["扩建", "调配"]}])
        self.assertCountEqual(dict(_required(ask)).values(), ["P0", "取舍", "扩建", "调配"])
        figure = body(block="annotated_figure", annotations=["待验"], figure={
            "type": "chart", "asset": "chart.column",
            "options": {"title": "核对", "note": "剔除退货", "legend_position": "none", "center_label": "auto"},
            "data": {"scope": "内部字段", "categories": ["西区", "东区"],
                     "series": [{"name": "被隐藏的图例", "values": [90, 0]}]},
        })
        self.assertCountEqual(dict(_required(figure)).values(), ["核对", "剔除退货", "西区", "东区", "待验"])
        self.assertIn(figure["id"] + ".figure.options.note", _missing(figure, [("", "核对西区东区待验")]))

    def test_nested_form_data_is_counted_without_configuration(self):
        form = body(block="form_template", columns=2, form_title="审查表", alt="替代文字",
                    metadata={"title": "内部名"}, style={"heading": "蓝色"},
                    sections=[{"items": [{"kind": "checkboxes", "options": ["现货", {"label": "延期"}]},
                                          {"kind": "fields", "fields": [{"label": "数量", "value": "2.5"}]}]}])
        required = dict(_required(form))
        self.assertCountEqual(required.values(), ["现货", "延期", "审查表", "数量", "2.5"])
        cards = body(block="option_cards", options=[{"title": "现货", "badge": "方案甲", "text": "已核"},
                                                    {"title": "调配", "subtitle": "后备"}])
        self.assertCountEqual(dict(_required(cards)).values(), ["现货", "方案甲", "已核", "调配", "后备"])
        total = _copy_floor({"blocks": []}, {"items": [form]})
        self.assertEqual(total["required_label_chars"], sum(map(len, required.values())))

    def test_duplicate_outcomes_on_distinct_branches_need_distinct_marks(self):
        block = body(block="ui.decision_tree", root={
            "question": "复核", "yes_label": "通过", "no_label": "驳回",
            "yes": {"question": "批准", "yes": {"outcome": "登记"}, "no": {"outcome": "转办"}},
            "no": {"outcome": "登记"},
        })
        marks = [("", t) for t in ("复核", "通过", "驳回", "批准", "登", "记", "转办")]
        self.assertEqual(_missing(block, marks), [block["id"] + ".root.no.outcome"])
        self.assertEqual(_missing(block, marks + [("", "登记")]), [])

    def test_values_are_anchored_to_their_cards_and_heading(self):
        block = body(block="kpi_strip", heading="在库量", items=[
            {"label": "东区", "value": 12, "unit": "万件", "note": "未核"},
            {"label": "西区", "value": 12, "unit": "件", "note": "已核"},
        ])
        pairs = [("heading", "在库量"), ("k1-label", "东区"), ("k1-val", "12万件"), ("k1-note", "未核"),
                 ("k2-label", "西区"), ("k2-val", "12件"), ("k2-note", "已核")]
        self.assertEqual(_missing(block, local(block, pairs)), [])
        for changed in [{"k1-val": "112万件"}, {"k1-val": "12件", "k2-val": "12万件"},
                        {"k1-note": "已核", "k2-note": "未核"}, {"heading": "非在库量"}]:
            wrong = local(block, [(key, changed.get(key, title)) for key, title in pairs])
            self.assertTrue(_missing(block, wrong))

    def test_numbers_are_indivisible_and_duplicated_cells_count_separately(self):
        block = body(block="evidence_table", columns=["甲", "乙"], rows=[[12, 12]])
        okay = [("", t) for t in ("甲", "乙", "12", "12")]
        self.assertFalse(_missing(block, okay))
        for wrong in [("112",), ("12.1",), ("1", "2"), ("-12",), ("12,000",), ("0.12",)]:
            marks = okay[:-1] + [("", s) for s in wrong]
            self.assertEqual(_missing(block, marks), [block["id"] + ".rows[0][1]"])
        changed = dict(block, rows=[[4, 5]])
        wrong = [(block["id"] + f"#text-{i}", t) for i, t in enumerate(("甲", "乙", "5", "4"), 1)]
        self.assertEqual(len(_missing(changed, wrong)), 2)

    def test_rendered_amounts_use_component_precision_and_unit_inheritance(self):
        composition = body(block="composition_bar", show_total=False, total=5100.25, total_label="总盘",
                           unit=" 万元", parts=[{"label": "甲", "value": 4100.25}, {"label": "乙", "value": 1000}])
        self.assertCountEqual(dict(_required(composition)).values(), ["4,100.25", "1,000", "万元", "甲", "乙"])
        grouped = local(composition, [("inner--q-pl1-1", "甲"), ("inner--q-ps2-2", "4,100.25万元·80.4%"),
                                      ("inner--q-pl3-3", "乙"), ("inner--q-ps4-4", "1,000万元·19.6%")])
        self.assertFalse(_missing(composition, grouped))
        self.assertTrue(_missing(dict(composition, unit="元"), grouped))
        fork = body(block="fork_paths", source={"value": 2500.125, "unit": "条"})
        self.assertCountEqual(dict(_required(fork)).values(), ["2,500.125", "条"])
        funnel = body(block="funnel_flow", unit="备选", stages=[
            {"value": 2500.0, "unit": "条", "label": "上报"}, {"value": 99, "unit": "条", "label": "确认"}])
        self.assertCountEqual(dict(_required(funnel)).values(), ["2,500", "99", "条", "条", "上报", "确认"])

    def test_small_multiples_override_and_share_categories(self):
        sample = body(block="small_multiples", kind="diverging", categories=["春", "夏"], unit="件",
                      panels=[{"title": "甲", "values": [3, -1]}, {"title": "乙", "values": [0, 4], "labels": ["早", "晚"]}])
        labels = ["统一纵轴刻度：-1~4(件)", "甲", "+3", "春", "-1", "夏", "乙", "+0", "早", "+4", "晚"]
        pairs = local(sample, [(f"art--text-{i}-{i}", text) for i, text in enumerate(labels, 1)])
        self.assertEqual(_missing(sample, pairs), [])
        wrong = deepcopy(sample)
        wrong["panels"][0]["values"].reverse()
        self.assertTrue(_missing(wrong, pairs))
        wrong["panels"][0].update(labels=["近", "远"])
        self.assertNotIn("春", dict(_required(wrong)).values())

    def test_bridge_signed_values_and_conditional_unit(self):
        bridge = body(block="budget_bridge", unit="万元", steps=[
            {"id": "start", "kind": "start", "value": 25.0, "label": "上期"},
            {"id": "gain", "kind": "delta", "value": 1.5, "label": "新增"},
            {"id": "end", "kind": "total", "label": "当期"},
        ])
        self.assertCountEqual(dict(_required(bridge)).values(), ["上期", "新增", "当期", "25", "+1.5"])
        bridge["comparison"] = {"from": "start", "to": "end"}
        self.assertIn("万元", dict(_required(bridge)).values())

    def test_summary_id_cannot_turn_coordinates_or_style_into_labels(self):
        block = body(block="risk_heatmap", style={"title": "内部"},
                     risks=[{"title": "延期", "impact": 5, "likelihood": 4, "role": "decorative", "value": 28}])
        self.assertEqual(dict(_required(block)), {block["id"] + ".risks[0].title": "延期"})
        status = body(block="status_track", group_labels={"risk": "须核实", "done": "未用到"},
                      items=[{"label": "验收", "status": "blocked"}])
        self.assertCountEqual(dict(_required(status)).values(), ["验收", "须核实"])
        status["summary"] = {"value": "1/3", "label": "当前"}
        narrow = [("art--a-sv1-1", "1/3"), ("art--a-sl2-2", "当前"), ("art--a-lb4-4", "验收")]
        self.assertFalse(_missing(status, local(status, narrow)))
        wide = narrow + [("art--a-grp5-5", "已核实1项")]
        self.assertTrue(_missing(status, local(status, wide)))


if __name__ == "__main__":
    unittest.main()
