"""Behavioral limits of the fast path for PPT module identity checks."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

from test_ppt_runtime import runtime


@unittest.skipUnless(importlib.util.find_spec("pptx"), "PPT runtime dependency python-pptx unavailable")
class RuntimeIdentityCostTests(unittest.TestCase):
    def setUp(self):
        # Import real helpers first. Only the discovery root is changed below.
        self.helpers = runtime._engine_modules()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        for override in (patch.object(runtime, "ENGINE", self.root),
                         patch.object(sys, "path", sys.path.copy())):
            override.start()
            self.addCleanup(override.stop)

    def test_exact_absolute_names_need_no_filesystem_resolution(self):
        here = self.scripts / "htr_identity_probe.py"
        here.touch()
        module = ModuleType(here.stem)
        module.__file__ = str(here)
        with patch.dict(sys.modules, {module.__name__: module}), patch.object(
            type(here), "resolve", side_effect=AssertionError("redundant path resolution")
        ):
            self.assertEqual(runtime._engine_modules(), self.helpers)

    def test_new_sources_module_replacement_and_package_initializers_are_rechecked(self):
        pkg = self.scripts / "htr_new_runtime"
        pkg.mkdir()
        for filename, name in (("nested.py", "htr_new_runtime.nested"),
                               ("__init__.py", "htr_new_runtime")):
            here = pkg / filename
            module = ModuleType(name)
            module.__file__ = str(self.root / "other.py")
            with self.subTest(name=name), patch.dict(sys.modules, {name: module}):
                self.assertEqual(runtime._engine_modules(), self.helpers)
                here.touch()
                with self.assertRaisesRegex(runtime.PptRuntimeError, "conflicting PPT module"):
                    runtime._engine_modules()
                module.__file__ = str(here)
                self.assertEqual(runtime._engine_modules(), self.helpers)
                sys.modules[name] = ModuleType(name)
                with self.assertRaisesRegex(runtime.PptRuntimeError, "conflicting PPT module"):
                    runtime._engine_modules()

    def test_changing_engine_root_rechecks_loaded_files(self):
        here = self.scripts / "htr_identity_probe.py"
        here.touch()
        other = self.root / "other" / "scripts"
        other.mkdir(parents=True)
        (other / here.name).touch()
        module = ModuleType(here.stem)
        module.__file__ = str(here)
        with patch.dict(sys.modules, {module.__name__: module}):
            self.assertEqual(runtime._engine_modules(), self.helpers)
            with (
                patch.object(runtime, "ENGINE", other.parent),
                self.assertRaisesRegex(runtime.PptRuntimeError, "conflicting PPT module"),
            ):
                runtime._engine_modules()

    def test_nonidentical_spellings_still_resolve_to_the_same_file(self):
        here = self.scripts / "htr_identity_probe.py"
        here.touch()
        nested = self.scripts / "nested"
        nested.mkdir()
        module = ModuleType(here.stem)
        module.__file__ = str(nested / ".." / here.name)
        with patch.dict(sys.modules, {module.__name__: module}):
            self.assertEqual(runtime._engine_modules(), self.helpers)
            module.__file__ = str(nested / ".." / "other.py")
            with self.assertRaisesRegex(runtime.PptRuntimeError, "conflicting PPT module"):
                runtime._engine_modules()

    def test_objects_that_mimic_the_expected_filename_do_not_get_a_shortcut(self):
        here = self.scripts / "htr_identity_probe.py"
        here.touch()
        actual = str(self.root / "external.py")

        class FakeString(str):
            def __eq__(self, other):
                return True

        class FakePath:
            def __fspath__(self):
                return actual

            def __str__(self):
                return str(here)

            def __eq__(self, other):
                return True

        module = ModuleType(here.stem)
        for location in (FakeString(actual), FakePath()):
            with (
                self.subTest(kind=type(location)),
                patch.dict(sys.modules, {module.__name__: module}),
                patch.object(module, "__file__", location, create=True),
                self.assertRaisesRegex(runtime.PptRuntimeError, "conflicting PPT module"),
            ):
                runtime._engine_modules()

    def test_missing_helpers_are_checked_again_after_warmup(self):
        from svg_quality import checker
        self.assertEqual(runtime._engine_modules(), self.helpers)
        with (
            patch.object(checker, "_resolve_project_font_sizes", None),
            self.assertRaisesRegex(runtime.PptRuntimeError, "measurement helpers"),
        ):
            runtime._engine_modules()
