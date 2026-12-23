"""The final stack can spend measured spare height only on an automatic focal chart."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from test_auto_layout_end_expansion import _capture, _intent
from test_auto_layout_stack_reflow import _group
import presentation_auto_layout as solver
import presentation_chart_expansion as expansion
from presentation_library import profile_identity, profile_path
from presentation_theme_pack import SCHEMA
from report_ppt import DEFAULT_TEMPLATE, load_template


def _stack(first=True):
    return _intent("composition_bar", "population-pyramid", "claim_evidence", reverse=first)


class StackExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = _capture(_stack())
        cls.last = _capture(_stack(False))

    def test_spare_height_preserves_every_item_and_replays_both_orders(self):
        for case, first in ((self.first, True), (self.last, False)):
            old, new, _, _, attempt = case["comparison"]
            doc, author, report = case["doc"], case["author"], case["report"]
            self.assertEqual(case["original"], doc)
            self.assertEqual(report["expansion_preflights"], 1)
            self.assertEqual(case["calls"], report["measured"] + 2)
            plan = report["pages"][0]
            note = plan["chart_expansion"]
            self.assertEqual((note["preflights"], note["selected"]), (1, 0))
            self.assertEqual(note["terminal_budget"]["topology"], "stack")
            self.assertEqual(note["reserve_px"], 40)
            self.assertEqual(plan["choice"]["block"], "stack")
            self.assertEqual(plan["metrics"], new)
            self.assertEqual(new["svg_sha256"], attempt["svg_sha256"])
            self.assertGreater(attempt["mark_span_gain_px"]["series"], 1.)
            self.assertGreater(min(attempt["occupied_delta"].values()), 0)
            self.assertGreater(new["focal_share"], old["focal_share"])
            self.assertLess(new["page_space"]["whitespace_ratio"], old["page_space"]["whitespace_ratio"])
            self.assertEqual(new["rendered_svg_chars"], old["rendered_svg_chars"])
            self.assertGreaterEqual(new["available_height_px"]*new["tail"], note["reserve_px"]-.001)
            gain = attempt["row_gain_px"]
            self.assertLessEqual(gain, note["spare_px"])
            for layer in ("slots", "inner_space"):
                def frame(metrics):
                    box = metrics[layer]["comp"]
                    return box if layer == "slots" else box["child_xywh"]
                a, b = frame(old), frame(new)
                self.assertEqual((a[0], *a[2:]), (b[0], *b[2:]))
                self.assertAlmostEqual(b[1]-a[1], gain if first else 0, places=5)
            for model in expansion._MODELS:
                for field in ("blank_cells", "bottom_rows"):
                    self.assertLessEqual(new["visual_space"][model][field], old["visual_space"][model][field])
            items = deepcopy(_group(author)["items"])
            self.assertEqual(items[int(not first)].pop("aspect_ratio"), attempt["aspect_ratios"]["series"])
            self.assertEqual(items, _group(doc)["items"])
            saved = json.loads(json.dumps(author, allow_nan=False))
            echoed = solver.preflight_document(
                saved, page_observer=lambda svg, **_: hashlib.sha256(svg.encode()).hexdigest())
            self.assertEqual(echoed["pages"][0]["measurement"], new["svg_sha256"])
            again, warm = solver.solve_auto_layout(doc, prior=report)
            self.assertEqual(again, author)
            self.assertEqual(warm["pages"][0]["chart_expansion"], note)

    def test_lock_footer_and_untrusted_prior_cannot_grant_space(self):
        stale = deepcopy(self.first["report"])
        stale["pages"][0]["chart_expansion"]["spare_px"] = 999
        locked = _stack()
        locked["locks"] = {"/pages/0/blocks/1/items/0": deepcopy(_group(locked)["items"][0])}
        footer = _stack()
        footer["pages"][0]["blocks"].append(dict(id="foot", block="source_footer", text="来源记录"))
        with patch.object(expansion, "expand_chart_height", wraps=expansion.expand_chart_height) as expand:
            for doc in (locked, footer):
                author, report = solver.solve_auto_layout(doc, prior=stale)
                self.assertEqual(_group(author)["items"], _group(doc)["items"])
                self.assertNotIn("chart_expansion", report["pages"][0])
            expand.assert_not_called()
        _, warm = solver.solve_auto_layout(_stack(), prior=stale)
        self.assertEqual(warm["pages"][0]["chart_expansion"], self.first["report"]["pages"][0]["chart_expansion"])

    def test_missing_evidence_disables_only_the_optional_refinement(self):
        old, _, _, _, _ = self.first["comparison"]
        (paint, group, _), _ = self.first["paint"]
        page = self.first["doc"]["pages"][0]
        for which in ("positions", "shell", "padding", "tail", "bounds", "compressed", "uncharted", "skin"):
            with self.subTest(which=which):
                authored, base, metrics = deepcopy((page, paint, old))
                if which == "positions":
                    metrics["slots"]["comp"][1] += 2
                elif which == "shell":
                    metrics["visual_space"]["shell"] = "other"
                elif which == "padding":
                    base["layout"]["nodes"][0]["effective_padding"][3] += 1
                elif which == "tail":
                    metrics["tail"] += .01
                elif which == "bounds":
                    base["layout"]["bounds"][3] += 10
                elif which == "compressed":
                    metrics["adaptive_chart_height"] = {"charts": ["series"]}
                elif which == "uncharted":
                    metrics["inner_space"]["comp"]["status"] = "not_assessable"
                else:
                    authored["blocks"][1]["items"][0]["options"] = {"show_values": True}
                note = dict(attempts=[], selected=None, preflights=0)
                self.assertIsNone(expansion.expand_chart_height(authored, 1, group, metrics, base,
                                                                 lambda _: self.fail("unproven trial"), note))
                self.assertEqual(note["preflights"], 0)

    def test_real_token_overrides_and_a_bound_theme_keep_the_natural_stack(self):
        profiled = _stack()
        profiled["brief"]["design_profile"] = profile_identity()
        themed = _stack()
        _, _, tokens = load_template()
        themed["brief"]["theme_pack"] = dict(schema=SCHEMA, id="engineering",
                                              theme_slots=tokens["theme"]["slots"],
                                              fonts=tokens["font"]["families"])
        with tempfile.TemporaryDirectory() as folder:
            template = Path(folder)
            (template / "templates").mkdir()
            for name in ("tokens.json", "tokens.schema.json", "page-catalog.json"):
                data = (DEFAULT_TEMPLATE / "templates" / name).read_bytes()
                (template / "templates" / name).write_bytes(data)
            for case, opts in ((profiled, {}), (profiled, dict(tokens=profile_path())),
                               (themed, {}), (_stack(), dict(template_root=template)),
                               (_stack(), dict(tokens=DEFAULT_TEMPLATE / "templates/tokens.json"))):
                with self.subTest(options=opts, profile=case["brief"].get("design_profile")):
                    author, report = solver.solve_auto_layout(case, prior=self.first["report"], **opts)
                    plan, = report["pages"]
                    self.assertEqual(plan["choice"]["block"], "stack")
                    self.assertEqual(_group(author)["items"], _group(case)["items"])
                    self.assertNotIn("chart_expansion", plan)
                    self.assertEqual(report.get("expansion_preflights", 0), 0)
                    self.assertEqual(author["brief"], case["brief"])

    def test_omitted_default_options_and_partial_observers_do_not_lose_the_winner(self):
        author = _stack()
        raw = deepcopy(_group(author))
        _group(author)["block"] = "stack"
        _group(author).pop("relation")
        page = deepcopy(author["pages"][0])
        plan = solver._solve_page(author, page, [(0, 1)], 0, 1, {}, "test", None, raw_group=raw)
        self.assertEqual(plan["metrics"], self.first["comparison"][1])
        self.assertEqual(plan["chart_expansion"]["preflights"], 1)
        real = solver.preflight_document
        for field in ("tokens", "scene"):
            def partial(doc, **options):
                observe = options["page_observer"]

                def without_optional_field(**kw):
                    kw.pop(field, None)
                    return observe(**kw)

                return real(doc, **dict(options, page_observer=without_optional_field))

            with self.subTest(missing=field), patch.object(solver, "preflight_document", side_effect=partial):
                natural, report = solver.solve_auto_layout(_stack())
                plan, = report["pages"]
                self.assertEqual(plan["choice"]["block"], "stack")
                self.assertEqual(plan["metrics"], self.first["comparison"][0])
                self.assertEqual(_group(natural)["items"], raw["items"])
                self.assertNotIn("chart_expansion", plan)

    def test_tampering_cannot_win_on_area_or_frame_size_alone(self):
        old, new, before, after, attempt = self.first["comparison"]
        for wrong in ("chart", "sibling", "content", "marks", "focus", "void", "tail", "slot", "warning",
                      "header", "wrapper", "order", "baseline"):
            with self.subTest(wrong=wrong):
                changed, revised = deepcopy((new, after))
                if wrong == "chart":
                    revised["inner"]["series"][3] += 1
                elif wrong == "sibling":
                    revised["inner"]["comp"][1] += 1
                elif wrong == "content":
                    revised["signature"] = "different"
                elif wrong == "marks":
                    revised["plots"]["series"]["sizes"] = before["plots"]["series"]["sizes"]
                elif wrong == "focus":
                    changed["focal_share"] = old["focal_share"]
                elif wrong == "void":
                    changed["visual_space"]["geom3"]["blank_cells"] = old["visual_space"]["geom3"]["blank_cells"] + 1
                elif wrong == "tail":
                    changed["visual_space"]["trained10"]["bottom_rows"] += 1
                elif wrong == "slot":
                    changed["slots"]["series"][1] -= 1
                elif wrong == "header":
                    revised["frames"]["head--title"][1] += 20
                elif wrong == "wrapper":
                    revised["frames"]["comp--body"][1] += 20
                elif wrong == "order":
                    revised["layout"]["nodes"].reverse()
                elif wrong == "baseline":
                    paint, group, targets = deepcopy(self.first["paint"][1])
                    svg = ET.fromstring(paint["svg"])
                    heading = next(n for n in svg.iter() if n.get("id") == "head--title")
                    for n in heading.iter():
                        if "y" in n.attrib:
                            n.set("y", str(float(n.attrib["y"]) + 20))
                    paint["svg"] = ET.tostring(svg, encoding="unicode")
                    revised = expansion._snapshot(paint, group, targets)
                else:
                    changed["review_codes"].append("new")
                self.assertNotEqual(expansion._compare(old, changed, before, revised, deepcopy(attempt)), "improved", wrong)

    def test_refinement_error_preserves_natural_candidate(self):
        with patch.object(expansion, "_snapshot", side_effect=ValueError("unverified diagram")):
            author, report = solver.solve_auto_layout(_stack())
        plan = report["pages"][0]
        self.assertEqual(_group(author)["items"], _group(_stack())["items"])
        self.assertEqual(plan["metrics"], self.first["comparison"][0])
        self.assertIsNone(plan["chart_expansion"]["selected"])
        self.assertEqual(plan["chart_expansion"]["error"], "ValueError")


if __name__ == "__main__":
    unittest.main()
