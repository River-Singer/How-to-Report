"""Real BD knowledge dependencies and complete CLI loading; no model cases."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[1]
KNOWLEDGE = PROJECT / "skill-src/shared/knowledge/business-discovery"


class DiscoveryKnowledgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="bd-real-knowledge-")
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        cls.package = cls.root / "installed"
        shutil.copytree(PROJECT / "skill-src/shared/scripts", cls.package / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        cls.knowledge = cls.package / "knowledge/business-discovery"
        shutil.copytree(KNOWLEDGE, cls.knowledge)
        (cls.package / "SKILL.md").write_text("Isolated canonical knowledge fixture", encoding="utf-8")
        cls.entries = {entry["id"]: entry for entry in json.loads(
            (cls.knowledge / "catalog.json").read_text(encoding="utf-8"))["entries"]}

    def command(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-I", "-X", "utf8",
             str(self.package / "scripts/discovery_context.py"), *map(str, args)],
            cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr.decode("utf-8"))
        return result

    def load(self, *ids):
        args = ["load"]
        for name in ids:
            args.extend(["--id", name])
        result = self.command(*args)
        emitted = result.stdout.decode("utf-8")
        self.assertLessEqual(len(emitted), 24000)
        self.assertNotIn("\r\n", emitted)
        packet = json.loads(emitted)
        self.assertEqual(packet["requested_ids"], list(ids))
        self.assertEqual(packet["semantic_quality"], "not_assessed")
        self.assertEqual(len(packet["loaded_ids"]), len(set(packet["loaded_ids"])))
        self.assertEqual([item["id"] for item in packet["documents"]], packet["loaded_ids"])
        included = set()
        for document in packet["documents"]:
            entry = self.entries[document["id"]]
            self.assertTrue(set(entry["requires"]).issubset(included))
            raw = (self.knowledge / entry["path"]).read_bytes()
            self.assertEqual(document["path"], entry["path"])
            self.assertEqual(document["text"], raw.decode("utf-8-sig"))
            self.assertEqual(document["sha256"], hashlib.sha256(raw).hexdigest())
            included.add(document["id"])
        return packet

    def test_all_registered_units_load_completely_with_the_default_budget(self):
        # Exercises actual catalog closures, not synthetic two-file examples.
        for name in self.entries:
            with self.subTest(knowledge_id=name):
                packet = self.load(name)
                self.assertIn(name, packet["loaded_ids"])

    def test_inspect_accounts_for_every_registered_resource_without_bodies(self):
        packet = json.loads(self.command("inspect").stdout)
        self.assertTrue(packet["valid"])
        self.assertEqual(set(packet["loaded_ids"]), set(self.entries))
        for document in packet["documents"]:
            raw = (self.knowledge / self.entries[document["id"]]["path"]).read_bytes()
            self.assertEqual(document["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(document["characters"], len(raw.decode("utf-8-sig")))
            self.assertNotIn("text", document)

    def test_startup_pair_is_a_complete_explicit_read(self):
        packet = self.load("workflow", "cognitive-quality-contract")
        self.assertIn("method-problem-formation", packet["loaded_ids"])
        self.assertIn("method-evidence-argument", packet["loaded_ids"])
        self.assertNotIn("scenario-it-operations-budget", packet["loaded_ids"])
        self.assertFalse(any(name.startswith("operator-") for name in packet["loaded_ids"]))

    def test_scenario_does_not_eagerly_load_unselected_professional_responsibilities(self):
        packet = self.load("scenario-it-operations-budget")
        self.assertTrue({"scenario-patterns", "proof-obligation"}.issubset(packet["loaded_ids"]))
        for domain in ("management-accounting", "procurement-economics",
                       "it-service-management", "argumentation-framework"):
            with self.subTest(domain=domain):
                self.assertIn(domain, self.entries["scenario-it-operations-budget"]["related"])
                self.assertNotIn(domain, packet["loaded_ids"])
                selected = self.load("scenario-it-operations-budget", domain)
                self.assertIn(domain, selected["loaded_ids"])

    def test_service_and_cost_concepts_do_not_require_a_procurement_conclusion(self):
        service = self.load("it-service-management")
        self.assertEqual(service["loaded_ids"], ["it-service-management"])
        costs = self.load("management-accounting")
        self.assertEqual(costs["loaded_ids"], ["management-accounting"])
        purchase = self.load("procurement-economics")
        self.assertIn("management-accounting", purchase["loaded_ids"])
        self.assertNotIn("enterprise-management", purchase["loaded_ids"])
        self.assertNotIn("it-service-management", purchase["loaded_ids"])

    def test_real_scenario_budget_boundary_never_emits_partial_text(self):
        args = ["load", "--id", "scenario-it-operations-budget"]
        full = self.command(*args).stdout
        characters = len(full.decode("utf-8"))
        exact = self.command(*args, "--budget-chars", characters)
        self.assertEqual(exact.stdout, full)
        rejected = self.command(*args, "--budget-chars", characters - 1, success=False)
        self.assertEqual(rejected.stdout, b"")
        self.assertIn("no partial output", rejected.stderr.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
