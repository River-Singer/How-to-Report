"""The audit and export entry points must work without a caller-supplied import path."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
SHARED = SOURCE / "shared" / "scripts"
HTR = SOURCE / "how-to-report" / "scripts"

LOAD = """\
import importlib.util, sys
from pathlib import Path
script, shared = map(Path, sys.argv[1:])
spec = importlib.util.spec_from_file_location("isolated_entry", script)
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)
import pptx_facts, pptx_copy_rules, pptx_connections, pptx_visibility, write_boundary
for dep in (pptx_facts, pptx_copy_rules, pptx_connections, pptx_visibility, write_boundary):
    assert Path(dep.__file__).resolve().parent == shared, dep.__file__
"""


class IsolatedEntryTests(unittest.TestCase):
    def run_isolated(self, cwd, *args):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", *args],
            cwd=cwd, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_cli_and_file_import_use_local_helpers(self):
        for source in (SHARED / "audit_checklist.py", HTR / "ppt_runtime.py"):
            with tempfile.TemporaryDirectory() as tmp:
                scripts = Path(tmp).resolve() / "standalone" / "scripts"
                scripts.mkdir(parents=True)
                for path in (source, SHARED / "write_boundary.py", *SHARED.glob("pptx_*.py")):
                    shutil.copyfile(path, scripts / path.name)
                for entry, helpers in ((source, SHARED), (scripts / source.name, scripts)):
                    for args in ((entry, "--help"), ("-c", LOAD, entry, helpers)):
                        with self.subTest(script=entry, mode=args[0]):
                            self.run_isolated(tmp, *args)

    def test_storyline_audit_and_fingerprints_use_only_the_active_tree(self):
        probe = """\
import json, sys
from pathlib import Path
local, expected = map(Path, sys.argv[1:])
sys.path.insert(0, str(local))
import report_engine, presentation_storyline_bridge as bridge, presentation_doctor as doctor
import presentation_compiler, presentation_preflight
import presentation_sources, svg_asset_validator
report_engine.external_target(Path.cwd() / "author.json")
_, report = bridge.compile_storyline_to_author(bridge.storyline_template())
assert "fact_disposition_audit" in report
assert Path(report_engine._import_audit_checklist().__file__).parent == expected
assert Path(doctor._import_shared("pptx_facts").__file__).parent == expected
for name in ("run_store", "write_boundary", "fact_disposition", "pptx_copy_rules"):
    assert Path(sys.modules[name].__file__).parent == expected, sys.modules[name].__file__
print(json.dumps([presentation_compiler._compiler_identity(), presentation_preflight._engine_scripts_sha256()]))
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            scripts = root / "standalone/scripts"
            shutil.copytree(SOURCE.parent / "skills/how-to-report", scripts.parent,
                            ignore=shutil.ignore_patterns("__pycache__"))
            self.run_isolated(root, "-c", probe, HTR, SHARED)
            before = self.run_isolated(root, "-c", probe, scripts, scripts)
            adjacent = root / "shared/scripts"
            adjacent.mkdir(parents=True)
            for name in ("fact_disposition", "audit_checklist", "write_boundary", "run_store"):
                shutil.copyfile(scripts / f"{name}.py", adjacent / f"{name}.py")
            (adjacent / "other.py").write_text("# unrelated to this build\n", encoding="utf-8")
            self.assertEqual(self.run_isolated(root, "-c", probe, scripts, scripts), before)

    def test_standalone_audit_recomputes_the_same_copy_and_artifact_checks(self):
        from test_pptx_audience_gate import package, shape, slide

        skills = SOURCE.parent / "skills"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            standalone = root / "independent"
            shutil.copytree(skills / "report-audit", standalone, ignore=shutil.ignore_patterns("__pycache__"))
            self.assertFalse((root / "how-to-report").exists())
            built = root / "built"
            (built / "inputs").mkdir(parents=True)
            # Three independent failures. The source term appears only after fact binding.
            doc = {"facts": {"review": {"value": "请您确认"}}, "pages": [
                {"id": "quote", "blocks": [{"id": "ask", "block": "callout_banner",
                                              "label": "责任", "text": "{{fact:review}}"}]},
                {"id": "logic", "blocks": [{"id": "house", "block": "house_pillars",
                                              "roof": "阶段", "foundation": "组织保障"}]},
            ]}
            receipt = {"project_id": "isolation", "revision": 1, "input_sha256": "0" * 64,
                       "pages": [{"id": p["id"]} for p in doc["pages"]]}
            (built / "inputs/presentation.project.json").write_text(json.dumps(doc), encoding="utf-8")
            (built / "engine-receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
            pptx = package(root / "test.pptx", {3: slide(shape(3, "字" * 201)), 8: slide(shape(7, "正文"))})

            def generate(folder):
                return json.loads(self.run_isolated(
                    root, folder / "scripts/audit_checklist.py", "generate", "--build-dir", built, "--pptx", pptx,
                ))

            review = generate(standalone)
            self.assertNotIn("copy_review_error", review)
            self.assertEqual(review, generate(skills / "how-to-report"))
            self.assertEqual(review["pages"][0]["copy_review"]["author_estimated_chars"], 6)
            self.assertEqual(review["voice_flagged_pages"], ["quote"])
            self.assertEqual(review["archetype_flagged_pages"], ["logic"])
            self.assertEqual(review["rendered_over_200_pages"], ["quote"])
            self.assertEqual(review["audience_observations"]["blockers"][0]["category"], "copy_over_200")

            # A renamed installed bundle still owns its helpers even in a source-like path.
            renamed = root / "skill-src/shared"
            shutil.copytree(standalone, renamed)
            self.assertEqual(review, generate(renamed))

            # A damaged standalone installation must not silently borrow a neighbor.
            (standalone / "scripts/presentation_copy_budget.py").rename(root / "omitted.py")
            sibling = root / "how-to-report/scripts"
            sibling.mkdir(parents=True)
            shutil.copyfile(root / "omitted.py", sibling / "presentation_copy_budget.py")
            self.assertIn("copy_review_error", generate(standalone))
            (renamed / "scripts/presentation_copy_budget.py").rename(root / "omitted-renamed.py")
            shutil.copytree(sibling, renamed.parent / "how-to-report/scripts")
            self.assertIn("copy_review_error", generate(renamed))

    def test_audit_helper_projection_checks_sources_and_collisions(self):
        spec = importlib.util.spec_from_file_location("audit_packager", SOURCE.parent / "tools/package_skills.py")
        assert spec and spec.loader
        packager = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(packager)
        audit = "scripts/audit_checklist.py"
        helpers = {name: (HTR.parent / name).read_bytes() for name in packager.AUDIT_COPY_SOURCES}
        common = ({audit: (SHARED / "audit_checklist.py").read_bytes()}, {"scripts"})
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "tools").mkdir()
            (project / "tools/package_profiles.json").write_text(json.dumps({
                "report-audit": {"shared_files": [audit]},
            }), encoding="utf-8")
            selected, _ = packager.select_shared(project, "report-audit", {}, common, htr=helpers)
            self.assertEqual(set(selected), {audit, *helpers})
            for name in helpers:
                with self.subTest(missing=name):
                    reduced = {k: v for k, v in helpers.items() if k != name}
                    with self.assertRaisesRegex(packager.PackageError, "missing copy review dependency"):
                        packager.select_shared(project, "report-audit", {}, common, htr=reduced)
                self.assertFalse((SOURCE.parent / "business-discovery" / name).exists())
            collision = (common[0], {"scripts", "scripts/PRESENTATION_COPY_BUDGET.PY"})
            with self.assertRaisesRegex(packager.PackageError, "collision"):
                packager.select_shared(project, "report-audit", {}, collision, htr=helpers)
