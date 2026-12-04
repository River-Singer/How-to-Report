"""Design composition keeps evidence roots separate from assets and output paths."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src/how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "skill-src/shared/scripts")]
from presentation_designs import design_catalog, compose_design_document
from presentation_template_designs import instantiate_template_design
from presentation_preflight import preflight_document


class DesignSourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs, self.outputs, self.assets, self.cwd = [self.root/n for n in ("inputs", "outputs", "assets", "cwd")]
        for p in (self.inputs, self.outputs, self.assets, self.cwd):
            p.mkdir()
        self.material = self.inputs/"source.md"
        self.material.write_bytes(b"Exact synthetic evidence.\n")
        self.digest = hashlib.sha256(self.material.read_bytes()).hexdigest()
        # A decoy makes accidental use of --assets observably wrong.
        (self.assets/"source.md").write_bytes(b"Not the adopted source.\n")

    def request(self, mode="measured"):
        measured = design_catalog("design.chart/side")["example"]["pages"][0]
        anchored = design_catalog("design.source-house/page-01")["example"]["pages"][0]
        return {"design_request_version": "0.1", "project_id": "source-root-test",
                "sources": [{"id": "s", "revision": 1, "binding": {"kind": "local", "ref": "source.md", "sha256": self.digest}}],
                "pages": [measured] if mode == "measured" else [anchored] if mode == "anchor" else [measured, anchored]}

    def write(self, path, value):
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def cli(self, *args, success=True):
        result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPTS/"report_engine.py"), *map(str,args)],
                                cwd=self.cwd, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout+result.stderr)
        return result

    def test_normal_cli_measured_anchor_mixed_relocated_author_then_build(self):
        for mode in ("measured", "anchor", "mixed"):
            with self.subTest(mode=mode):
                request = self.request(mode)
                input_path = self.write(self.inputs/(mode+".json"), request)
                before = input_path.read_bytes()
                out = self.outputs/(mode+".json")
                report = self.outputs/(mode+"-report.json")
                derived = self.outputs/(mode+"-template")
                args = ["design-compose", "--input", input_path, "--output", out, "--report", report, "--assets", self.assets]
                if mode != "measured":
                    args += ["--output-template", derived]
                response = json.loads(self.cli(*args).stdout)
                author = json.loads(out.read_text(encoding="utf-8"))
                self.assertEqual(author["sources"][0]["binding"], {"kind": "local", "ref": str(self.material.resolve()), "sha256": self.digest})
                detail = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(detail["preflight"]["source_bindings"]["verified"], 1)
                if mode != "anchor":
                    self.assertEqual(detail["methods"]["measured-layout"]["preflight"]["source_bindings"]["verified"], 1)
                # Execute the returned command, changing only the documented output placeholder.
                target = self.outputs/(mode+"-built")
                next_args = [str(target) if str(a) == "NEW_BUILD_DIRECTORY" else a for a in response["next_command"][2:]]
                self.cli(*next_args)
                receipt = json.loads((target/"engine-receipt.json").read_text(encoding="utf-8"))
                manifest = json.loads((target/receipt["source_bindings"]["ref"]).read_text(encoding="utf-8"))
                binding = manifest["bindings"][0]
                self.assertEqual(binding["expected_sha256"], self.digest)
                self.assertEqual(Path(binding["files"][0]["origin"]), self.material.resolve())
                self.assertEqual((target/binding["files"][0]["ref"]).read_bytes(), self.material.read_bytes())
                self.assertEqual(input_path.read_bytes(), before)

    def test_cli_same_directory_keeps_relative_binding_with_distinct_assets(self):
        request = self.request()
        self.cli("design-compose", "--input", self.write(self.inputs/"request.json", request),
                 "--output", self.inputs/"author.json", "--report", self.outputs/"report.json", "--assets", self.assets)
        author = json.loads((self.inputs/"author.json").read_text(encoding="utf-8"))
        self.assertEqual(author["sources"], request["sources"])

    def test_bad_evidence_is_rejected_before_source_template_or_author_creation(self):
        cases = (("hash", "0"*64, "source.md"), ("parent", self.digest, "../source.md"),
                 ("missing", self.digest, "only-assets.md"))
        (self.assets/"only-assets.md").write_bytes(self.material.read_bytes())
        for mode in ("anchor", "mixed"):
            for label, digest, ref in cases:
                with self.subTest(mode=mode, error=label):
                    request = self.request(mode)
                    request["sources"][0]["binding"].update(sha256=digest, ref=ref)
                    stem = mode+"-"+label
                    result = self.cli("design-compose", "--input", self.write(self.inputs/(stem+".json"), request),
                        "--output", self.outputs/(stem+".json"), "--report", self.outputs/(stem+"-report.json"),
                        "--output-template", self.outputs/(stem+"-template"), "--assets", self.assets, success=False)
                    self.assertFalse((self.outputs/(stem+".json")).exists())
                    self.assertFalse((self.outputs/(stem+"-template")).exists())
                    self.assertIn("SHA-256" if label == "hash" else "parent traversal" if label == "parent" else "only-assets.md", result.stderr)
        self.assertEqual(hashlib.sha256(self.material.read_bytes()).hexdigest(), self.digest)

    def test_sdk_requires_explicit_source_root_and_rechecks_observed_bytes(self):
        request = self.request()
        for fn in (compose_design_document, instantiate_template_design):
            with self.subTest(function=fn.__name__):
                with self.assertRaisesRegex(ValueError, "source_root"):
                    fn(request, asset_root=self.inputs)
                author, report = fn(request, source_root=self.inputs, asset_root=self.assets)
                self.assertEqual(author["sources"], request["sources"])
                self.assertEqual(report["preflight"]["source_bindings"]["verified"], 1)
        original = copy.deepcopy(request)
        def changed(*args, **kwargs):
            report = preflight_document(*args, **kwargs)
            self.material.write_bytes(b"Changed after preflight observed it.")
            return report
        with patch("presentation_preflight.preflight_document", side_effect=changed), self.assertRaisesRegex(ValueError, "source bytes changed"):
            instantiate_template_design(request, source_root=self.inputs, asset_root=self.assets)
        self.assertEqual(request, original)


if __name__ == "__main__":
    unittest.main()
