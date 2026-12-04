"""Registered asset identities cannot be asserted over arbitrary persistent trees."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src/how-to-report"
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(OWN / "scripts"))
from presentation_grid_planner import plan_grid_document
from presentation_registration import lock_document
from presentation_preflight import preflight_document
from presentation_compiler import build_project
from report_ppt import read_json


class RegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        request = read_json(OWN / "assets/design-system/examples/grid-patterns.json")
        request["pages"] = [request["pages"][1]]
        cls.custom, _ = plan_grid_document(request)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.author = lock_document(self.custom)

    def test_registered_build_preflight_and_fact_reflow(self):
        first = preflight_document(self.author)
        self.assertTrue(first["valid"])
        self.assertEqual(first["production_inputs"][0]["mode"], "registered")
        self.author["facts"]["scope"]["value"] = "More declared text with conditions. " * 5
        receipt = build_project(self.author, self.root / "build", geometry_policy="computed")
        self.assertEqual(receipt["production_inputs"][0]["asset"]["id"], "grid.G02")
        self.assertEqual(receipt["pages"][0]["grid"]["evidence"], "registered-replay")
        self.assertEqual(receipt["pages"][0]["template_designs"], {})
        solved = read_json(self.root / "build" / receipt["pages"][0]["layout"]["report_ref"])
        self.assertNotEqual(first["pages"][0]["layout"], solved["report"])

    def test_tree_tampering_fails_both_and_custom_remains_available(self):
        self.author["pages"][0]["layout"]["padding"][0] += 10
        for operation in (lambda: preflight_document(self.author), lambda: build_project(self.author, self.root / "bad", geometry_policy="computed")):
            with self.assertRaisesRegex(ValueError, "trusted lowering"):
                operation()
        del self.author["pages"][0]["registration"]
        result = preflight_document(self.author)
        self.assertTrue(result["valid"])
        self.assertEqual(result["production_inputs"][0]["mode"], "custom")

    def test_wrong_asset_identity_and_unknown_parameters_rejected(self):
        for key, value in (("id", "grid.G03"), ("sha256", "0" * 64), ("version", "999")):
            bad = deepcopy(self.author)
            bad["pages"][0]["registration"][key] = value
            with self.assertRaisesRegex(ValueError, "identity"):
                preflight_document(bad)
        bad = deepcopy(self.author)
        bad["pages"][0]["grid_source"]["page"]["groups"][0]["blocks"][0]["element"]["frame"] = [0, 0, 10, 10]
        bad["pages"][0].pop("registration")
        with self.assertRaises(ValueError):
            lock_document(bad)

    def test_recipe_cache_ignored_but_source_contract_checked(self):
        from presentation_recipes import compose_document
        request = read_json(OWN / "assets/design-system/examples/three-recipes.json")
        request["pages"] = request["pages"][:1]
        author = lock_document(compose_document(request))
        author["pages"][0]["elements"][0]["frame"] = [-999, -999, 1, 1]
        self.assertTrue(preflight_document(author)["valid"])
        author["pages"][0]["recipe_source"]["slots"]["main"]["frame"] = [0, 0, 1, 1]
        with self.assertRaisesRegex(ValueError, "request differs"):
            preflight_document(author)

    def test_production_lock_cli_and_legacy_policy_refusal(self):
        source = self.root / "custom.json"
        source.write_text(json.dumps(self.custom), encoding="utf-8")
        locked = self.root / "locked.json"
        result = subprocess.run([sys.executable, str(OWN / "scripts/report_engine.py"), "production-lock",
                                 "--input", str(source), "--output", str(locked)], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        with self.assertRaisesRegex(ValueError, "requires computed"):
            build_project(read_json(locked), self.root / "bad", geometry_policy="legacy-replay")


if __name__ == "__main__":
    unittest.main()
