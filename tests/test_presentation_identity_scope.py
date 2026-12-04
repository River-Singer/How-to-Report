"""Operation-local byte identity reuse without timestamp or cross-build caches."""
from copy import deepcopy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src/how-to-report"
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(OWN / "scripts"))
import presentation_compiler as compiler
import presentation_library as library
import presentation_registration as registration
from presentation_grid_planner import plan_grid_document
from report_ppt import read_json, fingerprint


class DependencyBytesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.tree = self.root / "template"
        self.tree.mkdir()
        self.resource = self.tree / "unused.bin"
        self.resource.write_bytes(b"AAAA")
        self.system = self.root / "system"
        self.system.mkdir()
        (self.system / "registry.json").write_bytes(b'{"revision":1}')

    def test_same_length_same_mtime_and_membership_are_actual_byte_dependencies(self):
        original = compiler._tree_identity(self.tree)
        stamp = self.resource.stat()
        self.resource.write_bytes(b"BBBB")
        os.utime(self.resource, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertNotEqual(compiler._tree_identity(self.tree), original)
        self.resource.write_bytes(b"AAAA")
        self.assertEqual(compiler._tree_identity(self.tree), original)
        extra = self.tree / "unused-new.bin"
        extra.write_bytes(b"new")
        added = compiler._tree_identity(self.tree)
        self.assertNotEqual(added, original)
        extra.unlink()
        self.assertEqual(compiler._tree_identity(self.tree), original)

    def test_scope_uses_same_digest_contract_and_refreshes_every_operation(self):
        files = {"compiler.py": "fixed-test-hash"}
        import hashlib
        with patch.object(library, "SYSTEM", self.system), patch.object(compiler, "_compiler_identity", return_value=files):
            first = registration.identity("grid", "grid.example", self.tree)
            expected = dict(files)
            expected["design-system/registry.json"] = hashlib.sha256((self.system / "registry.json").read_bytes()).hexdigest()
            self.assertEqual(first["sha256"], fingerprint({"files": expected, "template_tree": compiler._tree_identity(self.tree)}))
            rows = [{"mode": "registered", "asset": first}]
            registration.stable_registrations(rows, self.tree)
            (self.system / "registry.json").write_bytes(b'{"revision":2}')
            with self.assertRaisesRegex(ValueError, "dependencies changed"):
                registration.stable_registrations(rows, self.tree)
            second = registration.identity("grid", "grid.example", self.tree)
            self.assertNotEqual(first, second)
            (self.system / "another.json").write_text("{}", encoding="utf-8")
            third = registration.identity("grid", "grid.example", self.tree)
            self.assertNotEqual(second, third)
            (self.system / "another.json").unlink()
            self.assertEqual(registration.identity("grid", "grid.example", self.tree), second)
            self.resource.write_bytes(b"CCCC")
            self.assertNotEqual(registration.identity("grid", "grid.example", self.tree), second)


class RegistrationScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        request = read_json(OWN / "assets/design-system/examples/grid-patterns.json")
        request["pages"] = request["pages"][:3]
        cls.custom, _ = plan_grid_document(request)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_multi_page_lock_and_build_each_read_complete_tree_twice(self):
        with patch.object(compiler, "_tree_identity", wraps=compiler._tree_identity) as tree:
            author = registration.lock_document(self.custom)
            self.assertEqual(tree.call_count, 2)  # capture and fresh end-of-lock validation
        for number in range(2):
            with patch.object(compiler, "_tree_identity", wraps=compiler._tree_identity) as tree:
                receipt = compiler.build_project(author, self.root / f"build-{number}", geometry_policy="computed")
                self.assertEqual(tree.call_count, 2)  # independent capture and recheck on every build
                self.assertEqual(len(receipt["production_inputs"]), 3)
                self.assertTrue(all(item["mode"] == "registered" for item in receipt["production_inputs"]))

    def test_mid_build_template_change_still_refuses_publication(self):
        author = registration.lock_document(self.custom)
        actual = compiler._tree_identity
        calls = 0
        def changed(root):
            nonlocal calls
            calls += 1
            value = actual(root)
            return value if calls == 1 else "changed-template-bytes"
        with patch.object(compiler, "_tree_identity", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "dependencies changed"):
                compiler.build_project(author, self.root / "failed", geometry_policy="computed")
        self.assertFalse((self.root / "failed").exists())
        self.assertFalse(list(self.root.glob(".presentation-build-*")))

    def test_actual_registry_byte_and_membership_changes_refuse_publication(self):
        system = self.root / "design-system"
        system.mkdir()
        resource = system / "unconsumed.json"
        extra = system / "extra.json"
        for change in ("same-size-mtime", "add", "remove"):
            with self.subTest(change=change), patch.object(library, "SYSTEM", system):
                resource.write_bytes(b'{"revision":1}')
                if extra.exists():
                    extra.unlink()
                author = registration.lock_document(self.custom)
                write = compiler._write_json
                def mutate_after_render(path, value):
                    write(path, value)
                    if path.name == "engine-receipt.json":
                        if change == "same-size-mtime":
                            stamp = resource.stat()
                            resource.write_bytes(b'{"revision":2}')
                            os.utime(resource, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
                        elif change == "add":
                            extra.write_bytes(b"{}")
                        else:
                            resource.unlink()
                output = self.root / change
                with patch.object(compiler, "_write_json", mutate_after_render), self.assertRaisesRegex(ValueError, "dependencies changed"):
                    compiler.build_project(author, output, geometry_policy="computed")
                self.assertFalse(output.exists())
                self.assertFalse(list(self.root.glob(".presentation-build-*")))


if __name__ == "__main__":
    unittest.main()
