"""Real counterexamples for a transparent finite layout comparison."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / "skill-src/how-to-report/scripts"), str(PROJECT / "skill-src/shared/scripts")]
from presentation_layout_quality import LayoutQualityError, rank_layout_candidates


def author():
    return {"schema_version": "0.1", "project_id": "quality-counterexamples", "revision": 1,
        "facts": {"sample": {"value": "synthetic"}}, "sources": [{"id": "example", "kind": "synthetic"}], "brief": {},
        "pages": [{"id": "content", "kind": "layout", "layout_version": "0.1", "job": "同内容几何对照",
            "layout": {"id": "flow", "type": "column", "padding": 24, "gap": 16, "align": "start",
                "surface": {"fill": "surface", "stroke": "none"}, "children": [
                    {"id": f"copy-{i}", "type": "leaf", "width": 500,
                     "element": {"type": "text", "role": "body", "text": text}}
                    for i, text in enumerate(("登记需求并核对所需材料。", "确认服务范围与共同基准。", "保留反馈记录以便后续核验。"))]}}]}


def request(candidates, expectations=None):
    return {"layout_quality_version": "0.1", "candidates": [{"id": name, "author": doc} for name, doc in candidates],
            "expectations": expectations or {}}


class LayoutQualityTests(unittest.TestCase):
    def test_same_content_aligned_beats_staggered_with_declared_alignment(self):
        aligned = author()
        staggered = deepcopy(aligned)
        staggered["pages"][0]["layout"]["children"][1]["margin"] = [48, 0, 0, 0]
        result = rank_layout_candidates(request([("z-aligned", aligned), ("a-staggered", staggered)],
            {"alignments": [{"page_id": "content", "node_ids": ["copy-0", "copy-1", "copy-2"], "edge": "left"}]}))
        self.assertEqual(result["ranking"], ["z-aligned", "a-staggered"])
        self.assertEqual(result["pareto_fronts"], [["z-aligned"], ["a-staggered"]])
        self.assertTrue(all(c["feasible"] for c in result["candidates"]))

    def test_giant_text_slots_receive_no_filled_area_reward(self):
        compact = author()
        giant = deepcopy(compact)
        for child in giant["pages"][0]["layout"]["children"]:
            child["height"] = 190
        result = rank_layout_candidates(request([("a-giant", giant), ("z-compact", compact)]))
        self.assertEqual(result["selected"], "z-compact")
        by_id = {c["id"]: c for c in result["candidates"]}
        self.assertEqual(by_id["a-giant"]["occupancy"][0]["text_envelope_union_px2"],
                         by_id["z-compact"]["occupancy"][0]["text_envelope_union_px2"])
        self.assertGreater(by_id["a-giant"]["metrics"]["text_leaf_excess_height_px"]["value"],
                           by_id["z-compact"]["metrics"]["text_leaf_excess_height_px"]["value"])
        self.assertIsNone(by_id["a-giant"]["occupancy"][0]["all_content_ink_area"])

    def test_high_density_overflow_cannot_enter_ranking(self):
        feasible = author()
        for child in feasible["pages"][0]["layout"]["children"]:
            child["element"]["text"] *= 15
            child["width"] = 1180
        overflow = deepcopy(feasible)
        for child in overflow["pages"][0]["layout"]["children"]:
            child["width"] = 140
        result = rank_layout_candidates(request([("a-dense-overflow", overflow), ("z-readable", feasible)]))
        self.assertEqual(result["ranking"], ["z-readable"])
        failed = result["candidates"][0]
        self.assertFalse(failed["feasible"])
        self.assertNotIn("rank", failed)
        self.assertEqual(failed["measurement"]["pages"][0]["diagnostic"]["code"], "layout_overflow")

    def test_spacing_intent_is_explicit_and_unknown_is_not_zero(self):
        regular = author()
        uneven = deepcopy(regular)
        uneven["pages"][0]["layout"]["children"][1]["margin"] = [0, 24, 0, 0]
        result = rank_layout_candidates(request([("a-uneven", uneven), ("z-regular", regular)],
            {"spacing": [{"node_ids": ["copy-0", "copy-1", "copy-2"], "axis": "y"}]}))
        self.assertEqual(result["selected"], "z-regular")
        self.assertNotIn("alignment_spread_px", result["comparison_dimensions"])
        self.assertTrue(all(c["metrics"]["alignment_spread_px"]["value"] is None for c in result["candidates"]))

    def test_content_change_or_smaller_font_is_not_an_equivalent_candidate(self):
        original = author()
        for change in ("text", "style"):
            altered = deepcopy(original)
            element = altered["pages"][0]["layout"]["children"][0]["element"]
            element[change] = "省略内容" if change == "text" else {"font_size": 9}
            with self.assertRaisesRegex(LayoutQualityError, "same complete ordered content"):
                rank_layout_candidates(request([("original", original), ("altered", altered)]))

    def test_stable_tie_break_and_no_input_mutation(self):
        source = request([("z-copy", author()), ("a-copy", author())])
        snapshot = deepcopy(source)
        first = rank_layout_candidates(source)
        second = rank_layout_candidates(source)
        self.assertEqual(first, second)
        self.assertEqual(first["ranking"], ["a-copy", "z-copy"])
        self.assertEqual(first["pareto_fronts"], [["a-copy", "z-copy"]])
        self.assertEqual(source, snapshot)

    def test_explicit_sequence_is_content_and_cannot_be_removed(self):
        connected = author()
        connected["pages"][0]["layout"]["connect"] = "sequence"
        for child in connected["pages"][0]["layout"]["children"]:
            child["element"] = {"type": "shape", "shape": "rect", "fill": "primary"}
            child["height"] = 50
        disconnected = deepcopy(connected)
        del disconnected["pages"][0]["layout"]["connect"]
        with self.assertRaisesRegex(LayoutQualityError, "same complete ordered content"):
            rank_layout_candidates(request([("connected", connected), ("disconnected", disconnected)]))


if __name__ == "__main__":
    unittest.main()
