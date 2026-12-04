"""Unified discovery preserves source ownership and truthful capability states."""
import hashlib
import json
from pathlib import Path
import sys
import shutil
import subprocess
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile


PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "skill-src/how-to-report"
sys.path.insert(0, str(SOURCE / "scripts"))
from presentation_library import author_atoms, library, profile_identity, profile_path
from report_ppt import DEFAULT_TEMPLATE, read_json
from presentation_source_designs import withdrawn_source_designs
ACTIVE_TEMPLATE_COUNT = 170 - len(withdrawn_source_designs())


class LibraryTests(unittest.TestCase):
    def test_author_atoms_are_insertable_through_the_normal_build(self):
        engine = [sys.executable, "-X", "utf8", "-B", str(SOURCE / "scripts/report_engine.py")]
        start = json.loads(subprocess.check_output([*engine, "atoms"]))
        doc = start["author"]
        prototype = doc["pages"].pop()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for spec in start["items"]:
                name = spec["id"]
                item = author_atoms(name)
                root = dict(prototype["layout"], id=f"{name}-root", children=[item["node"]])
                doc["pages"].append(dict(prototype, id=f"page-{name}", layout=root))
                if name == "image":
                    doc["assets"] = item["assets"]
                    file = item["copy_file"]
                    shutil.copyfile(SOURCE / file["from_skill"], folder / file["to_author"])
            doc["facts"]["pending"] = {"value": 9}
            by_id = {item["id"]: i for i, item in enumerate(start["items"], 1)}
            rich = doc["pages"][by_id["rich-text"] - 1]["layout"]["children"][0]
            rich["element"]["runs"][1]["text"] = {"parts": [{"ref": "pending"}, " 件"]}
            (folder / "author.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf8")
            build = subprocess.run([*engine, "build", "--input", "author.json", "--geometry-policy", "computed",
                                    "--output", "built", "--pptx", "out.pptx"], cwd=folder,
                                   capture_output=True, encoding="utf8")
            self.assertEqual(build.returncode, 0, build.stderr)
            self.assertEqual(json.loads(build.stdout)["page_count"], len(start["items"]))
            with ZipFile(folder / "out.pptx") as archive:
                def slide(name):
                    return ET.fromstring(archive.read(f"ppt/slides/slide{by_id[name]}.xml"))
                emphasis = next(r for r in slide("rich-text").iterfind(".//{*}r")
                                if r.findtext("{*}t") == "9 件")
                self.assertEqual(emphasis.find("{*}rPr").get("b"), "1")
                self.assertEqual(emphasis.find(".//{*}srgbClr").get("val").upper(), "0077C8")
                self.assertIsNotNone(slide("table").find(".//{*}tbl"))
                self.assertIsNotNone(slide("chart").find(".//{*}chart"))
                self.assertTrue(any(n.endswith(".xlsx") for n in archive.namelist()))
                self.assertIsNotNone(slide("image").find(".//{*}svgBlip"))
        with self.assertRaisesRegex(ValueError, "unknown author atom"):
            author_atoms("report-with-actions")

    def test_role_queries_match_identity_not_mentions_in_selection_guidance(self):
        designed = library(query=" DESIGNED-COMPOSITION ", limit=100)
        self.assertEqual(designed["total"], 4)
        self.assertEqual({r["id"] for r in designed["items"]}, {
            "recipe.editorial-pillars", "recipe.stage-ribbon", "recipe.capability-platform", "recipe.report-with-actions"})
        structural = library(query="structural-template", limit=100)
        self.assertEqual(structural["total"], ACTIVE_TEMPLATE_COUNT)
        self.assertTrue(all(r["presentation_role"] == "structural-template" for r in structural["items"]))
        self.assertEqual(library(query="结构基础候选", limit=100)["total"], ACTIVE_TEMPLATE_COUNT)
        self.assertEqual(library(query="语义及容量匹配时作为成稿设计候选", limit=100)["total"], 4)
        self.assertEqual(library(kind="template", query="designed-composition")["total"], 0)

    def test_template_adapter_has_all_current_variants_once(self):
        found, offset = [], 0
        while True:
            result = library(kind="template", offset=offset, limit=37)
            found.extend(record["id"] for record in result["items"])
            if result["next_offset"] is None:
                break
            offset = result["next_offset"]
        self.assertEqual(len(found), ACTIVE_TEMPLATE_COUNT)
        self.assertEqual(len(found), len(set(found)))

    def test_ft_versions_counts_license_and_nonexecutable_mapping(self):
        result = library(kind="chart-vocabulary", limit=100)
        self.assertEqual(result["total"], 68)
        self.assertTrue(all(not record["executable"] for record in result["items"]))
        self.assertEqual(library(kind="chart-vocabulary", status="high_level", limit=100)["total"], 10)
        description = library(identifier="chart-vocabulary.sunburst")
        self.assertEqual(description["status"], "backend_only")
        self.assertEqual(description["version_summary"]["poster_unique"], 66)
        self.assertEqual(description["provenance"]["license"]["id"], "CC-BY-SA-4.0")

    def test_component_contract_and_profile_are_real(self):
        component = library(identifier="component.progress-ring")
        self.assertIn("progress-ring", component["contract"]["definitions"])
        self.assertTrue(component["executable"])
        profile = library(identifier="profile.report-14pt")
        self.assertFalse(profile["executable"])
        self.assertAlmostEqual(profile["tokens"]["font"]["sizes"]["body"] * .75, 14)
        self.assertEqual(profile["tokens"]["theme"]["slots"]["dk1"], "#000000")
        self.assertEqual(profile["tokens"]["theme"]["slots"]["dk2"], "#505050")
        self.assertEqual(profile_identity()["sha256"], hashlib.sha256(profile_path().read_bytes()).hexdigest())

    def test_filters_and_limits_are_bounded(self):
        self.assertEqual({r["id"] for r in library(kind="recipe", query="证据")["items"]},
                         {"recipe.evidence-action", "recipe.report-with-actions"})
        self.assertTrue(library(kind="component", relationship="part-to-whole")["items"])
        self.assertEqual(library(kind="chart-vocabulary", executable=True)["total"], 0)
        for kwargs in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"offset": True},
                       {"kind": "unknown"}, {"status": "ready"}, {"query": "x" * 257}):
            with self.assertRaises(ValueError):
                library(**kwargs)

    def test_package_refs_exist_and_no_research_absolute_paths(self):
        for record in library(kind="recipe", limit=10)["items"]:
            for key in ("schema_ref", "compiler_ref", "example_ref"):
                self.assertTrue((SOURCE / record[key]).is_file(), record[key])
            for preview in record["preview_refs"]:
                self.assertTrue((SOURCE / preview["ref"]).is_file(), preview["ref"])
            self.assertNotIn("D:\\", json.dumps(record))
        vocabulary = read_json(SOURCE / "assets/design-system/visual-vocabulary.json")
        self.assertIn("Root verified", vocabulary["screenshot_status"])

    def test_custom_template_component_defaults_use_custom_tokens(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "custom-template"
            (root / "templates").mkdir(parents=True)
            shutil.copyfile(DEFAULT_TEMPLATE / "templates/page-catalog.json", root / "templates/page-catalog.json")
            shutil.copyfile(DEFAULT_TEMPLATE / "templates/tokens.schema.json", root / "templates/tokens.schema.json")
            tokens = read_json(DEFAULT_TEMPLATE / "templates/tokens.json")
            tokens["theme"]["slots"]["dk1"] = "#123456"
            (root / "templates/tokens.json").write_text(json.dumps(tokens), encoding="utf-8")
            result = library(root, identifier="component.comparison")
            self.assertEqual(result["contract"]["style_defaults"]["color"], "#123456")


if __name__ == "__main__":
    unittest.main()
