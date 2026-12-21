"""All requested card entries survive measured layout, or the field fails explicitly."""
from copy import deepcopy
from itertools import pairwise
import unittest
from xml.etree import ElementTree as ET

from test_auto_panel_reflow import CARD_STYLE_VARIANTS, TemplateInputError, _draw, _panel_measure, _sample


KINDS = {"organic_split_focus": ("bullets", 4), "swot_grid": ("strengths", 5),
         "okr_cascade": ("initiatives", 4), "option_cards": ("features", 6)}


def _case(kind, values):
    spec = _sample(kind)
    if kind == "organic_split_focus":
        spec["context_cards"] = [{"headline": "判断"}]
        spec["action_cards"] = [{"title": "动作", "bullets": values}]
    elif kind == "swot_grid":
        spec["strengths"] = values
    elif kind == "okr_cascade":
        spec["key_results"][0]["initiatives"] = values
    else:
        spec["options"][0]["features"] = [{"text": v, "included": i % 2 == 0} for i, v in enumerate(values)]
    return spec


def _text(svg):
    return "".join("".join(svg.itertext()).split())


class PanelContentTests(unittest.TestCase):
    def test_original_boundary_and_extra_entry_keep_order_and_pitch_on_all_skins(self):
        for kind, (_, upper) in KINDS.items():
            for n in (upper, upper + 1):
                words = [f"核对第{i}项" for i in range(n - 1)] + ["尾项保留"]
                for style in CARD_STYLE_VARIANTS:
                    with self.subTest(kind=kind, count=n, style=style):
                        spec = dict(_case(kind, words), style_variant=style)
                        svg = _draw(spec, 1120)
                        labels = [(node.text, float(node.get("y"))) for node in svg.findall("./{*}text")
                                  if any(word in node.text for word in words)]
                        self.assertEqual(len(labels), n)
                        for word, (value, _) in zip(words, labels, strict=True):
                            self.assertIn(word, value)
                        for (_, a), (_, b) in pairwise(labels):
                            self.assertGreaterEqual(b - a, 18.4)
                        self.assertNotIn("…", _text(svg))
                        self.assertEqual(ET.tostring(svg), ET.tostring(_draw(spec, 1120)))
                        if kind == "option_cards":
                            col = [t.text for t in svg.findall("./{*}text")
                                   if t.text in {"✓", "✕"} and float(t.get("x")) < 100]
                            self.assertEqual(col, ["✕" if i % 2 else "✓" for i in range(n)])

    def test_long_and_mixed_runs_wrap_without_repeated_bullets_or_loss(self):
        for key in KINDS:
            with self.subTest(key=key):
                words = ["核准原始基数和适用范围" * 6 + "原样保留", "A&B < 5 项"]
                spec = _case(key, words)
                svg = _draw(spec, 1120)
                text = _text(svg)
                self.assertNotIn("…", text)
                self.assertIn(words[0], text)
                self.assertIn("A&B<5项", text)
                if key == "option_cards":
                    self.assertEqual(text.count("✕"), 2)
                if key == "okr_cascade":
                    self.assertEqual(text.count("▸"), 6)
                if key == "swot_grid":
                    self.assertEqual(len(svg.findall("./{*}circle")), 8)

    def test_too_many_rows_and_malformed_lists_are_rejected_by_field(self):
        for kind, (field, _) in KINDS.items():
            for values in ([f"检查{i}" for i in range(22)], ["首项", None], ["密集内容" * 200]):
                with self.subTest(kind=kind, count=len(values)):
                    spec = _case(kind, values)
                    before = deepcopy(spec)
                    with self.assertRaisesRegex(TemplateInputError, field):
                        _draw(spec, 1120)
                    self.assertEqual(spec, before)
        for kind, field, container in [("organic_split_focus", "bullets", "action_cards"),
                                       ("okr_cascade", "initiatives", "key_results"),
                                       ("option_cards", "features", "options")]:
            spec = _sample(kind)
            spec[container][0][field] = "清单误作字符串"
            with self.assertRaisesRegex(TemplateInputError, field):
                _draw(spec, 1120)

    def test_progress_and_zero_are_readings_not_defaults(self):
        spec = _sample("okr_cascade")
        spec["key_results"] = [dict(title=0, progress=0, initiatives=[0]),
                               dict(title="实测", progress=54.625), dict(title="不提供数值")]
        svg = _draw(spec, 1120)
        text = [t.text for t in svg.findall("./{*}text")]
        for label in ("KR1 · 0%", "0", "▸ 0", "KR2 · 54.625%", "KR3"):
            self.assertIn(label, text)
        self.assertNotIn("KR3 · 0%", text)
        bars = [float(r.get("width")) for r in svg.findall("./{*}rect") if r.get("height") == "8"]
        self.assertEqual(len(bars), 3)
        self.assertAlmostEqual(bars[2] / bars[1], .54625, delta=.0002)
        spec["key_results"][1]["progress"] = 100
        self.assertIn("KR2·100%", _text(_draw(spec, 1120)))
        for value in (-.00001, 100.00001, "100.000000000000000001", "1e-400", "NaN", float("inf"), "七", None, True):
            spec["key_results"][1]["progress"] = value
            with self.subTest(value=value), self.assertRaisesRegex(TemplateInputError, r"key_results\[1\]\.progress"):
                _draw(spec, 1120)

    def test_zero_fields_and_long_dark_header_stay_visible(self):
        spec = _case("organic_split_focus", [0, "保留"])
        spec.update(card_style="dark_header_body", context_title=0, bridge_label=0, divider_label=0,
                    context_cards=[dict(tag=0, headline=0, detail=0)])
        title = "需要按实际可用空间分行的动作标题" * 3
        spec["action_cards"][0]["title"] = title
        svg = _draw(spec, 1120)
        self.assertIn(title, _text(svg))
        labels = [t.text for t in svg.findall("./{*}text")]
        self.assertIn("· 0", labels)
        self.assertEqual(labels.count("0"), 6)
        for key in ("context_title", "bridge_label", "divider_label"):
            with self.subTest(key=key), self.assertRaisesRegex(TemplateInputError, key):
                _draw(dict(spec, **{key: "超长" * 100}), 1120)
        opt = _case("option_cards", [0])
        opt["options"][0].update(badge=0, headline_value=0, subtitle=0, verdict=0)
        self.assertEqual([t.text for t in _draw(opt, 1120).findall("./{*}text")].count("0"), 5)
        swot = _case("swot_grid", [])
        swot["strengths"] = dict(title=0, items=[{"text": 0}])
        self.assertEqual([t.text for t in _draw(swot, 1120).findall("./{*}text")].count("0"), 2)

    def test_boundaries_reserve_the_footer_and_badge(self):
        spec = _case("option_cards", [f"核验{i}" for i in range(7)])
        spec["_max_height"] = 310
        spec["options"][0].update(recommended=True, badge="优先保留", verdict="末行不能被覆盖")
        svg = _draw(spec, 1120)
        texts = {t.text: t for t in svg.findall("./{*}text")}
        self.assertGreaterEqual(float(texts["末行不能被覆盖"].get("y")) - float(texts["核验6"].get("y")), 22)
        title = spec["options"][0]["title"]
        measure = _panel_measure()
        title_right = float(texts[title].get("x")) + measure(title, 14, True)
        self.assertLess(title_right, float(texts["优先保留"].get("x")) - measure("优先保留", 13, True) / 2)
        spec["options"][0]["features"].extend(["余量"] * 3)
        with self.assertRaisesRegex(TemplateInputError, "features"):
            _draw(spec, 1120)
        spec["options"][0]["badge"] = "原文不能截取" * 10
        with self.assertRaisesRegex(TemplateInputError, "badge"):
            _draw(spec, 1120)

    def test_narrow_bridge_label_stays_between_the_cards(self):
        spec = _case("organic_split_focus", ["完整动作"])
        spec.update(bridge_label="优先处理", context_title="原因", action_title="结果")
        svg = _draw(spec, 480)
        labels = svg.findall("./{*}text")[-2:]
        self.assertEqual("".join(t.text for t in labels), "优先处理")
        badge = svg.findall("./{*}rect")[-1]
        x, w = float(badge.get("x")), float(badge.get("width"))
        self.assertGreater(x, 20 + 480 * .295)
        self.assertLess(x + w, 480 * .495)
        self.assertGreater(float(labels[1].get("y")) - float(labels[0].get("y")), 18)
        arrow, = svg.findall("./{*}polygon")
        base = min(float(pair.split(",")[0]) for pair in arrow.attrib["points"].split())
        self.assertGreater(base - (x + w), 1.5)

    def test_option_badge_preserves_complete_titles_and_shared_baselines(self):
        spec = _sample("option_cards")
        measure = _panel_measure()
        before = deepcopy(spec)
        for style in CARD_STYLE_VARIANTS:
            for width in (576, 1120):
                with self.subTest(style=style, width=width):
                    svg = _draw(dict(spec, style_variant=style), width)
                    badges = [r for r in svg.findall("./{*}rect") if r.get("rx") == "11"]
                    self.assertEqual(len(badges), 1)
                    badge = badges[0]
                    texts = svg.findall("./{*}text")
                    by_text = {node.text: node for node in texts}
                    self.assertFalse(any(node.text.startswith(("·", "•")) for node in texts))
                    for field in ("title", "headline_value", "verdict"):
                        labels = [by_text[opt[field]] for opt in spec["options"]]
                        self.assertEqual(len({node.get("y") for node in labels}), 1)
                    self.assertEqual([float(by_text[opt["headline_value"]].attrib["font-size"])
                                      for opt in spec["options"]], [24.] * len(spec["options"]))
                    rules = [e for e in svg.findall("./{*}line") if e.get("stroke-width") == "1"]
                    self.assertEqual(len(rules), len(spec["options"]))
                    self.assertEqual(len({r.get("y1") for r in rules}), 1)
                    markers = [float(t.attrib["y"]) for t in texts if t.text in {"✓", "✕"}]
                    self.assertEqual(markers, markers[:2] * len(spec["options"]))
                    flagged, = [opt for opt in spec["options"] if opt.get("recommended")]
                    title = by_text[flagged["title"]]
                    if width == 576:
                        self.assertEqual(float(title.attrib["font-size"]), 16)
                        self.assertEqual(markers[1] - markers[0], 32)
                        below = by_text[flagged["headline_value"]] if style == "dark_header_body" else title
                        top = float(below.attrib["y"]) - float(below.attrib["font-size"])
                        self.assertGreaterEqual(top - float(badge.attrib["y"]) - float(badge.attrib["height"]), 8)
                    else:
                        self.assertEqual(float(title.attrib["font-size"]), 14)
                        self.assertEqual(markers[1] - markers[0], 28)
                        right = float(title.attrib["x"]) + measure(title.text, 14, True)
                        self.assertGreaterEqual(float(badge.attrib["x"]) - right, 12)
                    wide = _text(_draw(dict(spec, style_variant=style), 1120))
                    self.assertEqual(_text(svg), wide)
        self.assertEqual(spec, before)

    def test_feature_continuations_align_and_tight_height_keeps_the_base_type(self):
        spec = _sample("option_cards")
        for opt in spec["options"]:
            opt["features"].reverse()
        large = _draw(spec, 576)
        first = [e for e in large.findall("./{*}text") if e.text in {"✓", "✕"}]
        self.assertEqual(len(first), 6)
        self.assertEqual(len({t.get("y") for t in first[1::2]}), 1)
        self.assertGreater(float(first[1].attrib["y"]) - float(first[0].attrib["y"]), 32)
        tight = _draw(dict(spec, _max_height=310), 576)
        self.assertEqual(_text(large), _text(tight))
        self.assertEqual({n.get("font-size") for n in tight.findall("./{*}text") if n.text in {"✓", "✕"}}, {"13"})
        # A title that needs an extra line at 16px must keep the complete,
        # smaller one-line heading even though the column is tall.
        fallback = _draw(spec, 552)
        for opt in spec["options"]:
            node, = [n for n in fallback.findall("./{*}text") if n.text == opt["title"]]
            self.assertEqual(node.get("font-size"), "14")

    def test_short_card_keeps_its_list_when_another_column_has_a_long_subtitle(self):
        features = [f"保留{i}" for i in range(7)]
        subtitle = "年度新增预算全部落实到台账" * 5
        spec: dict = dict(block="option_cards", _max_height=310, options=[
            dict(title="甲", features=features, verdict="保底"),
            dict(subtitle=subtitle, verdict="建议"),
        ])
        for style in CARD_STYLE_VARIANTS:
            with self.subTest(style=style):
                node = _draw(dict(spec, style_variant=style), 576)
                text = _text(node)
                self.assertIn("方案2" + subtitle, text)
                self.assertNotIn("…", text)
                labels = [t for t in node.findall("./{*}text") if t.text in features]
                self.assertEqual([t.text for t in labels], features)
                self.assertEqual({t.get("font-size") for t in labels}, {"13"})
                footer, = [t for t in node.findall("./{*}text") if t.text == "保底"]
                self.assertGreaterEqual(float(footer.attrib["y"]) - float(labels[-1].attrib["y"]), 22)
        spec["options"][1]["features"] = ["有效", None]
        with self.assertRaisesRegex(TemplateInputError, r"options\[1\]\.features\[1\]"):
            _draw(spec, 576)

    def test_separate_badge_reclaims_only_surplus_space_above_the_value(self):
        spec = _sample("option_cards")
        spec["_max_height"] = 318
        card = spec["options"][1]
        card["features"] = [f"功能{i}" for i in range(7)]
        node = _draw(spec, 640)
        labels = {e.text: e for e in node.findall("./{*}text")}
        header, value = labels[card["title"]], labels[card["headline_value"]]
        self.assertEqual(float(value.attrib["font-size"]), 24)
        clearance = (float(value.attrib["y"]) - 24 - float(header.attrib["y"])
                     - .3 * float(header.attrib["font-size"]))
        self.assertGreaterEqual(clearance, 4)
        badge, = [r for r in node.findall("./{*}rect") if r.get("rx") == "11"]
        self.assertGreaterEqual(float(header.attrib["y"]) - float(header.attrib["font-size"])
                                - float(badge.attrib["y"]) - float(badge.attrib["height"]), 8)
        self.assertIn("功能6", labels)
        self.assertGreaterEqual(float(labels[card["verdict"]].attrib["y"]) - float(labels["功能6"].attrib["y"]), 22)
        card["features"].append("超限功能")
        with self.assertRaisesRegex(TemplateInputError, r"options\[1\]\.features"):
            _draw(spec, 640)

    def test_wrapped_context_headlines_have_separate_ink_envelopes(self):
        spec = _case("organic_split_focus", ["完整动作"])
        title = "审批审核实际进展及应对策略"
        spec.update(context_title="原因", action_title="结果",
                    context_cards=[dict(tag="说明", headline=title, detail="说明保留")])
        svg = _draw(spec, 480)
        rows = [e for e in svg.findall("./{*}text") if e.get("x") == "36.0"]
        self.assertEqual("".join(e.text for e in rows), "说明" + title + "说明保留")
        self.assertGreater(len(rows), 3)
        for prev, current in pairwise(rows):
            bottom = float(prev.attrib["y"]) + .3 * float(prev.attrib["font-size"])
            top = float(current.attrib["y"]) - float(current.attrib["font-size"])
            self.assertGreater(top - bottom, 1)

    def test_dark_header_ink_tracks_the_actual_light_theme_fill(self):
        from presentation_palette import contrast_ratio
        from presentation_ui_v037_blocks import V037_ARCHETYPE_GENERATORS

        colors = {"accent": "#FFF188", "risk": "#FFE7E7"}
        for kind in KINDS:
            with self.subTest(kind=kind):
                spec = _case(kind, ["末行"])
                spec.update(card_style="dark_header_body", style_variant="dark_header_body")
                if kind == "okr_cascade":
                    spec["key_results"][0]["tone"] = "risk"
                svg = ET.fromstring(V037_ARCHETYPE_GENERATORS[kind](spec, colors)[0])
                backgrounds = []
                checked = 0
                for e in svg:
                    if e.tag.endswith("}rect") and e.get("fill") not in (None, "none"):
                        x, y, w, h = (float(e.attrib[k]) for k in ("x", "y", "width", "height"))
                        backgrounds.append((x, y, x + w, y + h, e.attrib["fill"]))
                    if not e.tag.endswith("}text"):
                        continue
                    x = float(e.attrib["x"])
                    y = float(e.attrib["y"]) - .35 * float(e.attrib["font-size"])
                    bg = next(color for l, t, r, b, color in reversed(backgrounds) if l <= x <= r and t <= y <= b)
                    if bg in colors.values():
                        self.assertGreaterEqual(contrast_ratio(e.attrib["fill"], bg), 4.5, e.text)
                        checked += 1
                self.assertGreater(checked, 0)
