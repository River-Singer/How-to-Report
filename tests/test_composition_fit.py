"""Geometry ranker regression, unsupported inputs, and leakage safeguards."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "archive/ml-experiments/scripts"))
sys.path.insert(0, str(PROJECT / "skill-src/how-to-report/scripts"))
sys.path.insert(0, str(PROJECT / "evaluation/tools"))
import presentation_composition_fit as ranker  # noqa: E402
import train_composition_fit as experiment  # noqa: E402


def candidate(ratios=(3, 2)):
    rows, _ = experiment.pair_inputs(("chevron_flow", "status_track"), 0)
    return {"block": "split", "ratios": list(ratios), "items": rows}


class TestCompositionFit(unittest.TestCase):
    def test_only_resolved_two_block_layouts(self):
        example = candidate()
        unknown = dict(example, items=[{}, {}])
        for value in (None, 1, {}, [], {"items": []}, unknown,
                      dict(example, block="row"), dict(example, gap=-2),
                      dict(example, ratios=[2, 0]), dict(example, ratios=[True, 1]),
                      dict(example, ratios=[float("nan"), 3]),
                      dict(example, ratios=[2, 3, 4]), dict(example, ratios="3:2"),
                      dict(example, items=example["items"] * 2)):
            self.assertIsNone(ranker.composition_features(value))
            self.assertIsNone(ranker.predict_composition_fit(value))
        self.assertIsNone(ranker.composition_features(example, width=float("inf")))
        self.assertIsNone(ranker.composition_features(example, height=0))
        with patch.object(ranker, "_WEIGHTS", {}):
            self.assertIsNone(ranker.predict_composition_fit(example))

    def test_no_text_identity_and_no_mutations(self):
        block = candidate()
        original = deepcopy(block)
        x = ranker.composition_features(block)
        self.assertEqual(original, block)
        alias = deepcopy(block)
        for it in alias["items"]:
            it["block"] = "ui." + it["block"]
            it["id"] += "2"
        for it in alias["items"][0]["stages"]:
            it["title"] = "文" * len(it["title"])
        self.assertEqual(x, ranker.composition_features(alias))
        reverse = dict(block, items=block["items"][::-1], ratios=block["ratios"][::-1])
        self.assertEqual(x, ranker.composition_features(reverse))
        self.assertEqual(x, ranker.composition_features(candidate((6, 4))))

    def test_width_floor_and_computed_stress(self):
        left = ranker.composition_features(candidate((3, 2)))
        right = ranker.composition_features(candidate((2, 3)))
        self.assertGreater(ranker.predict_composition_fit(candidate((3, 2))),
                           ranker.predict_composition_fit(candidate((2, 3))))
        self.assertEqual(left["under_min"], 0)
        self.assertEqual(right["under_min"], 1)
        stack = ranker.composition_features(dict(candidate(), block="stack"))
        self.assertGreater(stack["vertical"], left["vertical"])

    def test_group_split_and_stable_ties(self):
        groups = experiment.split_groups()
        self.assertEqual(groups, experiment.split_groups())
        self.assertEqual(len(groups), len(experiment.TYPES) * (len(experiment.TYPES) - 1) // 2)
        self.assertEqual(set(groups.values()), {"train", "dev", "test"})
        self.assertTrue(all((b, a) not in groups for a, b in groups))
        rows = [{"pair": "A+B", "variant": 1, "clean": int(i == 1), "layout": str(i)}
                for i in range(3)]
        ranks = experiment.ranks(rows, lambda _: 0)
        self.assertEqual(ranks["A+B", 1]["rank"], 2)
        self.assertEqual(experiment.summarize(ranks)["hit1"], 0)
        self.assertEqual(experiment.summarize(ranks)["hit2"], 1)

    def test_training_is_deterministic_and_regularized(self):
        rows = [dict(x={"bias": 1.0, "pressure": float(i)}, clean=int(i < 3)) for i in range(6)]
        first = experiment.train(rows, penalty=1, component_terms=False, epochs=10)
        self.assertEqual(first, experiment.train(rows, penalty=1, component_terms=False, epochs=10))
        weights, trace = first
        self.assertLess(weights["pressure"], 0)
        self.assertLess(trace[-1]["objective"], trace[0]["objective"])


if __name__ == "__main__":
    unittest.main()
