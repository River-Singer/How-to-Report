"""Minimal BD projections and bounded migration, using synthetic package fixtures."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("bd_packager", PROJECT / "tools/package_skills.py")
packager = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packager)


class BDPackagingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="bd-packaging-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root / "project"
        self.shared = self.project / "skill-src/shared"
        self.put("tools/package_profiles.json", json.dumps({"business-discovery": {
            "shared_prefixes": ["knowledge/business-discovery/"],
            "shared_files": ["scripts/discovery_state.py"]}}))
        self.put("tools/package-entries/business-discovery.md",
                 "---\nname: business-discovery\ndescription: Synthetic standalone fixture\n---\n"
                 "[Index](knowledge/business-discovery/index.md)\n[State](scripts/discovery_state.py)\n")
        self.put("skill-src/shared/knowledge/business-discovery/index.md", "[Concept](concept.md)\n")
        self.put("skill-src/shared/knowledge/business-discovery/concept.md", "# Concept\n")
        self.put("skill-src/shared/knowledge/business-discovery/workflow.json", '{}')
        self.put("skill-src/shared/knowledge/report-only.md", "# Excluded\n")
        self.put("skill-src/shared/scripts/discovery_state.py", "from validate_run import value\n")
        self.put("skill-src/shared/scripts/validate_run.py", "value = 1\n")
        self.put("skill-src/shared/scripts/unrelated.py", "# Excluded\n")
        for relative in packager.CORE_REFERENCES:
            self.put("skill-src/shared/" + relative, "# Shared contract\n")
        profiles = json.loads((self.project / "tools/package_profiles.json").read_text())
        for skill in packager.SKILLS:
            profiles[skill] = {"shared_prefixes": [], "shared_files": []}
            self.put("skill-src/" + skill + "/SKILL.md",
                     f"---\nname: {skill}\ndescription: Synthetic release fixture\n---\n"
                     + "\n".join(f"[Contract]({path})" for path in packager.CORE_REFERENCES)
                     + "\n[Validator](scripts/validate_run.py)\n")
        self.put("tools/package_profiles.json", json.dumps(profiles))
        self.output = self.root / "business discovery skill"

    def put(self, relative, content):
        path = self.project / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_projection_excludes_unrelated_knowledge_and_includes_real_imports(self):
        payload = packager.expected_bd(self.project)
        self.assertIn("scripts/validate_run.py", payload)
        self.assertIn("knowledge/business-discovery/workflow.json", payload)
        self.assertNotIn("knowledge/report-only.md", payload)
        self.assertNotIn("scripts/unrelated.py", payload)
        self.assertNotIn("business-discovery", packager.SKILLS)

    def test_export_is_self_contained_and_check_is_read_only(self):
        payload = packager.expected_bd(self.project)
        packager.standalone_bd(self.output, payload)
        before = packager.tree(self.output)
        packager.standalone_bd(self.output, payload, check_only=True)
        self.assertEqual(before, packager.tree(self.output))
        (self.output / "SKILL.md").write_text("changed", encoding="utf-8")
        with self.assertRaises(packager.PackageError):
            packager.standalone_bd(self.output, payload, check_only=True)

    def test_unrecognized_destination_and_parent_traversal_are_not_overwritten(self):
        self.output.mkdir()
        (self.output / "private.txt").write_text("preserve")
        payload = packager.expected_bd(self.project)
        with self.assertRaises(packager.PackageError):
            packager.standalone_bd(self.output, payload)
        self.assertEqual((self.output / "private.txt").read_text(), "preserve")
        with self.assertRaises(packager.PackageError):
            packager.standalone_bd(self.root / ".." / "escaped", payload)

    def test_export_failure_restores_prior_payload(self):
        payload = packager.expected_bd(self.project)
        packager.standalone_bd(self.output, payload)
        before = packager.tree(self.output)
        changed = dict(payload)
        changed["knowledge/business-discovery/concept.md"] = b"changed"
        original = packager.replace_contents
        failed = False
        def fail_once(path, root, snapshot):
            nonlocal failed
            if path == self.output and not failed:
                failed = True
                (path / "SKILL.md").write_text("partial")
                raise OSError("synthetic install failure")
            return original(path, root, snapshot)
        with patch.object(packager, "replace_contents", side_effect=fail_once):
            with self.assertRaises(OSError):
                packager.standalone_bd(self.output, changed)
        self.assertEqual(before, packager.tree(self.output))

    def test_legacy_retirement_requires_final_export_and_unchanged_old_bytes(self):
        payload = packager.expected_bd(self.project)
        old = dict(payload)
        manifest = json.loads(old[packager.MANIFEST])
        manifest["package_version"] = "0.13.0"
        old[packager.MANIFEST] = json.dumps(manifest).encode()
        legacy = self.project / "skills/business-discovery"
        legacy.parent.mkdir()
        packager.standalone_bd(legacy, old)
        with self.assertRaises(packager.PackageError):
            packager.retire_legacy_bd(self.project)
        packager.standalone_bd(self.output, payload)
        (legacy / "extra.txt").write_text("preserve")
        with self.assertRaises(packager.PackageError):
            packager.retire_legacy_bd(self.project)
        (legacy / "extra.txt").unlink()
        git_bd = self.project / "business-discovery"
        packager.standalone_bd(git_bd, payload)
        replacement_before = packager.tree(git_bd)
        external_before = packager.tree(self.output)
        packager.retire_legacy_bd(self.project)
        self.assertFalse(legacy.exists())
        self.assertEqual(replacement_before, packager.tree(git_bd))
        self.assertEqual(external_before, packager.tree(self.output))

    def test_normal_cli_build_and_check_include_git_bd_without_export_side_effect(self):
        script = self.project / "tools/package_skills.py"
        script.write_bytes((PROJECT / "tools/package_skills.py").read_bytes())
        def cli(command, success=True):
            result = subprocess.run([sys.executable, "-X", "utf8", str(script), command],
                                    cwd=self.root, capture_output=True)
            self.assertEqual(result.returncode == 0, success, result.stderr.decode("utf-8"))
            return result
        cli("build")
        git_bd = self.project / "business-discovery"
        before = packager.tree(git_bd)
        self.assertEqual(before, packager.payload_snapshot(packager.expected_bd(self.project)))
        self.assertFalse(self.output.exists())
        self.assertFalse((self.project / "skills/business-discovery").exists())
        packager.standalone_bd(self.output, packager.expected_bd(self.project))
        self.assertEqual(before, packager.tree(self.output))
        cli("check")
        self.assertEqual(before, packager.tree(git_bd))
        (git_bd / "knowledge/business-discovery/concept.md").write_text("changed")
        cli("check", success=False)
        cli("build")
        self.assertEqual(before, packager.tree(git_bd))
        (git_bd / "unregistered").mkdir()
        cli("check", success=False)
        cli("build")
        self.assertEqual(before, packager.tree(git_bd))
        # Invalid BD input must be discovered before any release is replaced.
        concept = self.project / "skill-src/shared/knowledge/business-discovery/concept.md"
        original = concept.read_bytes()
        concept.write_text("[Missing](absent.md)", encoding="utf-8")
        all_before = {name: packager.tree(path) for name, path in
                      packager.managed_targets(self.project, {*packager.SKILLS, packager.BD_SKILL}).items()}
        cli("build", success=False)
        self.assertEqual(all_before, {name: packager.tree(path) for name, path in
                         packager.managed_targets(self.project, {*packager.SKILLS, packager.BD_SKILL}).items()})
        concept.write_bytes(original)
        # Retiring the separate historical location never touches this release.
        cli("retire-legacy-bd")
        self.assertEqual(before, packager.tree(git_bd))

    def test_bad_bd_source_or_unknown_destination_preserves_entire_release(self):
        packages = packager.expected_release(self.project)
        packager.build(self.project, packages)
        targets = packager.managed_targets(self.project, packages)
        before = {name: packager.tree(path) for name, path in targets.items()}
        self.put("skill-src/shared/knowledge/business-discovery/concept.md", "[Missing](missing.md)")
        with self.assertRaises(packager.PackageError):
            packager.expected_release(self.project)
        self.assertEqual(before, {name: packager.tree(path) for name, path in targets.items()})
        (targets[packager.BD_SKILL] / packager.MANIFEST).unlink()
        with self.assertRaises(packager.PackageError):
            packager.build(self.project, packages)
        for skill in packager.SKILLS:
            self.assertEqual(before[skill], packager.tree(targets[skill]))
        self.assertFalse((targets[packager.BD_SKILL] / packager.MANIFEST).exists())

    def test_third_target_failure_restores_all_packages_in_both_install_modes(self):
        packages = packager.expected_release(self.project)
        packager.build(self.project, packages)
        targets = packager.managed_targets(self.project, packages)
        before = {name: packager.tree(path) for name, path in targets.items()}
        changed = {name: {**payload, "revision.txt": b"next"} for name, payload in packages.items()}
        rename = Path.rename
        def fail_rename(path, target):
            if path.name == packager.BD_SKILL and path.parent.name.startswith(".package-build-"):
                raise OSError("third staged install failed")
            return rename(path, target)
        with patch.object(Path, "rename", new=fail_rename):
            with self.assertRaisesRegex(OSError, "third staged"):
                packager.build(self.project, changed)
        self.assertEqual(before, {name: packager.tree(path) for name, path in targets.items()})
        original = packager.replace_contents
        failed = False
        def fail_contents(path, root, snapshot):
            nonlocal failed
            if path == targets[packager.BD_SKILL] and not failed:
                failed = True
                (path / "SKILL.md").write_text("partial")
                raise OSError("third content install failed")
            return original(path, root, snapshot)
        with patch.object(packager, "replace_contents", side_effect=fail_contents):
            with self.assertRaisesRegex(OSError, "third content"):
                packager.build(self.project, changed, preserve_directories=True)
        self.assertEqual(before, {name: packager.tree(path) for name, path in targets.items()})
        self.assertFalse(list((self.project / "skills").glob(".package-build-*")))

    def test_failed_third_target_restore_keeps_all_recovery_backups(self):
        packages = packager.expected_release(self.project)
        packager.build(self.project, packages)
        targets = packager.managed_targets(self.project, packages)
        before = {name: packager.tree(path) for name, path in targets.items()}
        original = packager.replace_contents
        def fail_install_and_restore(path, root, snapshot):
            if path == targets[packager.BD_SKILL]:
                (path / "SKILL.md").write_text("partial")
                raise OSError("third target remains unavailable")
            return original(path, root, snapshot)
        with patch.object(packager, "replace_contents", side_effect=fail_install_and_restore):
            with self.assertRaisesRegex(packager.DirectoryRecoveryError, "backups retained"):
                packager.build(self.project, packages, preserve_directories=True)
        stages = list((self.project / "skills").glob(".package-build-*"))
        self.assertEqual(len(stages), 1)
        for name, old in before.items():
            self.assertEqual(packager.tree(stages[0] / (name + ".previous")), old)
        for name in packager.SKILLS:
            self.assertEqual(packager.tree(targets[name]), before[name])

    def test_first_windows_rename_fallback_includes_git_bd_and_preserves_all_roots(self):
        packages = packager.expected_release(self.project)
        packager.build(self.project, packages)
        targets = packager.managed_targets(self.project, packages)
        identities = {name: path.stat().st_ino for name, path in targets.items()}
        changed = {name: {**payload, "revision.txt": b"next"} for name, payload in packages.items()}
        rename = Path.rename
        def locked_first_backup(path, target):
            if path == targets[packager.SKILLS[0]]:
                error = PermissionError("simulated Windows first root lock")
                error.winerror = 5
                raise error
            return rename(path, target)
        with patch.object(Path, "rename", locked_first_backup):
            packager.build(self.project, changed)
        for name, path in targets.items():
            self.assertEqual(packager.tree(path), packager.payload_snapshot(changed[name]))
            self.assertEqual(path.stat().st_ino, identities[name])
        self.assertFalse(list((self.project / "skills").glob(".package-build-*")))

    def test_partial_new_git_bd_failure_restores_two_packages_and_removes_only_new_root(self):
        packages = packager.expected_release(self.project)
        old = {name: packages[name] for name in packager.SKILLS}
        packager.build(self.project, old)
        targets = packager.managed_targets(self.project, packages)
        before = {name: packager.tree(targets[name]) for name in old}
        self.put("unrelated/user.txt", "user material")
        replacement = {name: {**payload, "revision.txt": b"next"} for name, payload in packages.items()}
        original = packager.replace_contents
        failed = False
        def fail_new_bd(path, root, snapshot):
            nonlocal failed
            if path == targets[packager.BD_SKILL] and not failed:
                failed = True
                (path / "partial.txt").write_bytes(b"partial install")
                raise OSError("new BD partial write")
            return original(path, root, snapshot)
        with patch.object(packager, "replace_contents", fail_new_bd), self.assertRaisesRegex(OSError, "new BD partial"):
            packager.build(self.project, replacement, preserve_directories=True)
        self.assertFalse(targets[packager.BD_SKILL].exists())
        self.assertEqual(before, {name: packager.tree(targets[name]) for name in old})
        self.assertEqual((self.project / "unrelated/user.txt").read_text(), "user material")
        self.assertFalse(list((self.project / "skills").glob(".package-build-*")))

    def test_missing_markdown_resource_and_profile_root_fail_before_export(self):
        self.put("skill-src/shared/knowledge/business-discovery/concept.md", "[Missing](missing.md)")
        with self.assertRaises(packager.PackageError):
            packager.expected_bd(self.project)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
