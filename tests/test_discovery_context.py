"""Deterministic explicit context projection; no model/API or business case runs."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[1]


class DiscoveryContextTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="bd-context-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.package = self.root / "installed"
        shutil.copytree(PROJECT / "skill-src/shared/scripts", self.package / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (self.package / "SKILL.md").write_text("Synthetic package marker", encoding="utf-8")
        self.knowledge = self.package / "knowledge/business-discovery"
        self.knowledge.mkdir(parents=True)
        self.catalog = {"version": "0.1", "entries": [
            {"id": "base", "title": "基底", "summary": "基础概念", "path": "base.md", "requires": [], "related": ["other"]},
            {"id": "chosen", "title": "选择", "summary": "依赖基底", "path": "chosen.md", "requires": ["base"], "related": []},
            {"id": "other", "title": "关联", "summary": "不自动加载", "path": "other.md", "requires": [], "related": ["base"]},
        ]}
        self.write_catalog()
        for name in ("base", "chosen", "other"):
            (self.knowledge / f"{name}.md").write_text(f"# {name}\n完整原文、限制与反证。\n", encoding="utf-8")

    def write_catalog(self):
        (self.knowledge / "catalog.json").write_text(json.dumps(self.catalog, ensure_ascii=False), encoding="utf-8")

    def command(self, *args, success=True, script="discovery_context.py"):
        result = subprocess.run([sys.executable, "-I", "-X", "utf8", str(self.package / "scripts" / script), *map(str, args)],
                                cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def test_catalog_reads_only_metadata_and_does_not_invent_understanding(self):
        (self.knowledge / "base.md").unlink()
        result = json.loads(self.command("catalog").stdout)
        self.assertIn("no_concept_bodies_read", result["scope"])
        self.assertNotIn("documents", result)
        self.command("inspect", success=False)

    def test_load_follows_required_dependencies_only_with_full_text_and_hashes(self):
        result = json.loads(self.command("load", "--id", "chosen").stdout)
        self.assertEqual(result["loaded_ids"], ["base", "chosen"])
        self.assertEqual(len(result["documents"]), 2)
        self.assertEqual(result["documents"][0]["text"], (self.knowledge / "base.md").read_bytes().decode("utf-8"))
        self.assertEqual(len(result["documents"][0]["sha256"]), 64)
        self.assertEqual(result["semantic_quality"], "not_assessed")

    def test_character_budget_includes_json_wrapper_and_rejects_partial_output(self):
        full = self.command("load", "--id", "chosen").stdout
        self.command("load", "--id", "chosen", "--budget-chars", len(full))
        denied = self.command("load", "--id", "chosen", "--budget-chars", len(full) - 1, success=False)
        self.assertEqual(denied.stdout, "")
        self.assertIn("no partial output", denied.stderr)
        self.command("load", "--id", "chosen", "--budget-chars", 0, success=False)

    def test_emitted_utf8_characters_respect_budget_without_newline_normalization(self):
        command = [sys.executable, "-I", "-X", "utf8",
                   str(self.package / "scripts/discovery_context.py"), "load", "--id", "chosen"]
        first = subprocess.run(command, cwd=self.root, capture_output=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        emitted = first.stdout.decode("utf-8")
        self.assertNotIn("\r\n", emitted)
        budget = len(emitted)
        exact = subprocess.run([*command, "--budget-chars", str(budget)],
                               cwd=self.root, capture_output=True)
        self.assertEqual(exact.returncode, 0, exact.stderr)
        self.assertEqual(exact.stdout, first.stdout)
        refused = subprocess.run([*command, "--budget-chars", str(budget - 1)],
                                 cwd=self.root, capture_output=True)
        self.assertNotEqual(refused.returncode, 0)
        self.assertEqual(refused.stdout, b"")

    def test_unknown_id_missing_dependency_and_required_cycles_fail(self):
        self.command("load", "--id", "missing", success=False)
        self.catalog["entries"][0]["requires"] = ["chosen"]
        self.write_catalog()
        self.assertIn("cycle", self.command("catalog", success=False).stderr)
        self.catalog["entries"][0]["requires"] = ["missing"]
        self.write_catalog()
        self.assertIn("reference", self.command("catalog", success=False).stderr)

    def test_unsafe_paths_duplicate_ids_and_unknown_versions_fail(self):
        for value in ("../outside.md", "/outside.md", "C:/outside.md", "a\\b.md", "./base.md"):
            self.catalog["entries"][0]["path"] = value
            self.write_catalog()
            self.command("catalog", success=False)
        self.catalog["entries"][0]["path"] = "base.md"
        self.catalog["entries"][1]["id"] = "base"
        self.write_catalog()
        self.command("catalog", success=False)
        self.catalog["version"] = "900"
        self.write_catalog()
        self.command("catalog", success=False)

    def test_context_preserves_current_frontier_exact_versions_and_original_records(self):
        run = self.root / "work"
        self.command("init", run, "--run-id", "context-test", "--context", "Synthetic inquiry", script="discovery_state.py")
        before = (run / "run.json").read_bytes()
        result = json.loads(self.command("context", run, "--id", "chosen").stdout)
        state = result["current_state"]
        self.assertEqual(state["records"][0]["revision"], 1)
        self.assertEqual(state["records"][0]["text"], "Synthetic inquiry")
        self.assertIn("not complete evidence", state["scope"])
        self.assertEqual(result["knowledge"]["loaded_ids"], ["base", "chosen"])
        self.assertEqual(before, (run / "run.json").read_bytes())
        self.command("context", run, "--ref", "bd-context@2", success=False)
        self.command("context", run, "--ref", "bd-context@0", success=False)

    def test_inspect_has_hashes_without_bodies_and_no_bytecode(self):
        result = json.loads(self.command("inspect").stdout)
        self.assertTrue(result["valid"])
        self.assertEqual(len(result["documents"]), 3)
        self.assertTrue(all("text" not in document for document in result["documents"]))
        self.assertFalse(list(self.package.rglob("__pycache__")))

    def test_metadata_and_errors_are_utf8_lf_without_interpreter_encoding_flags(self):
        command = [sys.executable, "-I", str(self.package / "scripts/discovery_context.py")]
        for action in ("catalog", "inspect"):
            result = subprocess.run([*command, action], cwd=self.root, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            emitted = result.stdout.decode("utf-8")
            self.assertNotIn("\r\n", emitted)
            self.assertIn("基底", emitted)
            json.loads(emitted)
        result = subprocess.run([*command, "load", "--id", "不存在"], cwd=self.root, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        error = result.stderr.decode("utf-8")
        self.assertNotIn("\r\n", error)
        self.assertIn("不存在", json.loads(error)["error"])


if __name__ == "__main__":
    unittest.main()
