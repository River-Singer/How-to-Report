"""A candidate has one primary failure and may have other independently measured blockers."""
from copy import deepcopy
from itertools import product
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_auto_layout as solver


def _page(*, count=200, canvases=(), **metrics):
    measured = dict(missing_fields=[], ellipsis=[], conflicts=[], font_min_pt=9, body_min_pt=12,
                    available_height_px=500, loss=[0., 0., -.5])
    measured.update(metrics)
    return dict(valid=True, measurement=measured, rendered_svg_chars=count, canvas_svgs=canvases,
                warnings=[{"code": "body_underfill"}])


def _solve(observations, title):
    items = [dict(id=role, block="callout_banner", label="范围", text="样本", focus_role=role)
             for role in ("context", "focal")]
    page = dict(id="p", blocks=[dict(id="head", block="slide_header", title=title),
                                dict(id="pair", block="stack", items=items)])
    author = dict(pages=[page])
    results = [dict(tokens_sha256="tokens", source_bindings={}, pages=[deepcopy(p)]) for p in observations]
    with patch.object(solver, "preflight_document", side_effect=results), \
            patch.object(solver, "predict_composition_fit", return_value=None):
        return solver._solve_page(author, deepcopy(page), [(0, 1)], 0, 1, {}, "test", None)


class AutoLayoutBlockerTests(unittest.TestCase):
    def test_all_gate_combinations_preserve_priority_and_collapse_duplicate_evidence(self):
        gates = [("non_native", "editability"), ("incomplete_copy", "visibility"),
                 ("label_fit", "readability"), ("text_minimum", "readability"), ("copy_budget", "copy")]
        for flags in product((False, True), repeat=len(gates)):
            with self.subTest(flags=flags):
                vector, missing, conflict, small, long = flags
                art = dict(editability="vector_picture_svgblip" if vector else "native_shapes",
                           text_box_warnings=["overflow"] if conflict else [])
                page = _page(count=201 if long else 200, canvases=[art], missing_fields=["x"] if missing else [],
                             ellipsis=["x"] if missing else [], conflicts=["a"] if conflict else [],
                             body_min_pt=11.99 if small else 12)
                row = {}
                solver._assess(row, page)
                expected = [g for g, hit in zip(gates, flags) if hit]
                self.assertEqual(row["valid"], not expected)
                self.assertEqual("additional_blockers" in row, len(expected) > 1)
                self.assertEqual("non_native_editability" in row, vector)
                if not expected:
                    self.assertEqual(set(row), {"valid", "metrics"})
                    continue
                issues = [row, *row.get("additional_blockers", ())]
                self.assertEqual([(b["code"], b["layer"]) for b in issues], expected)
                for b in issues:
                    self.assertEqual(b["action"], solver._ACTION[b["layer"]])
                    self.assertTrue(b["reason"])

    def test_vector_types_and_unknown_preserve_only_observed_information(self):
        modes = ["vector_picture_svgblip", "vector_picture_fallback"]
        for canvases, expected in (([dict(editability=m) for m in modes + modes + ["native_shapes"]], sorted(modes)),
                                   ([{}, {"editability": None}], ["unknown"])):
            with self.subTest(modes=expected):
                row = {}
                solver._assess(row, _page(canvases=canvases))
                self.assertEqual(row["code"], "non_native")
                self.assertEqual(row["non_native_editability"], expected)
                self.assertNotIn("raster", row["reason"])
                self.assertNotIn("additional_blockers", row)

    def test_missing_body_is_not_small_text_and_warning_is_enough_for_label_fit(self):
        art = dict(editability="native_shapes", text_box_warnings=["clipped"])
        row = {}
        solver._assess(row, _page(canvases=[art], body_min_pt=None, font_min_pt=8.99))
        self.assertEqual(row["code"], "label_fit")
        self.assertEqual([b["code"] for b in row["additional_blockers"]], ["text_minimum"])
        self.assertEqual(solver._next_actions([row], dict(minimum_excess=0)), [row["action"]])
        ok = {}
        solver._assess(ok, _page(body_min_pt=None))
        self.assertTrue(ok["valid"])

    def test_unmeasured_failure_is_not_augmented_from_partial_data(self):
        row = {}
        page = _page(count=250, font_min_pt=8)
        page.update(valid=False, error="renderer stopped", diagnostic=dict(stage="layout"))
        solver._assess(row, page)
        self.assertEqual(row["code"], "unmeasured")
        self.assertNotIn("metrics", row)
        self.assertNotIn("additional_blockers", row)

    def test_unsolved_page_keeps_primary_counts_and_budget_prefix_then_appends_new_actions(self):
        failed = dict(valid=False, error="container cannot contain its children", diagnostic=dict(stage="layout"))
        measured = _page(count=230, ellipsis=["name"], conflicts=["label"], font_min_pt=8)
        n = len(solver._CHOICES)
        for over in (False, True):
            with self.subTest(over=over):
                page = _solve([failed] + [measured] * (n - 1), "题" * (201 if over else 1))
                self.assertEqual(page["failures"], {"slot_capacity": 1, "incomplete_copy": n - 1})
                self.assertEqual(bool(page["copy_floor"]["minimum_excess"]), over)
                actions = solver._ACTION
                prefix = sorted([actions["capacity"], actions["visibility"]])
                expected = ([actions["copy"]] if over else []) + prefix + [actions["readability"]]
                if not over:
                    expected.append(actions["copy"])
                self.assertEqual(page["next_actions"], expected)

    def test_solved_page_keeps_rejections_local_to_their_candidates(self):
        page = _solve([_page(count=201, font_min_pt=8)] + [_page()] * (len(solver._CHOICES) - 1), "题")
        self.assertEqual(page["choice"], solver._CHOICES[1])
        self.assertEqual(page["first_feasible_at"], 2)
        self.assertEqual(page["trials"][0]["additional_blockers"][0]["code"], "copy_budget")
        self.assertNotIn("failures", page)
        self.assertNotIn("next_actions", page)


if __name__ == "__main__":
    unittest.main()
