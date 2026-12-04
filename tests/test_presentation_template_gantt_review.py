"""Independent checks for public computed inputs and external token inheritance."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src/how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "skill-src/shared/scripts")]
from presentation_composition import component_catalog
from presentation_compiler import build_project
from presentation_library import profile_path
from presentation_template_designs import instantiate_template_design, template_design_catalog
from report_ppt import load_template, fingerprint


def walk(node):
    yield node
    for child in node.get("children", []):
        yield from walk(child)


class TemplateGanttReviewTests(unittest.TestCase):
    def test_discovered_example_is_a_geometry_free_intrinsic_input(self):
        contract = component_catalog("template-gantt")
        self.assertNotIn("density", contract)
        self.assertNotIn("style", contract["optional"])
        self.assertNotIn("frame", contract["example"])
        self.assertEqual(contract["layout_example"]["sizing"], "intrinsic")
        self.assertEqual(contract["layout_example"]["element"], contract["example"])

    def test_computed_build_consumes_external_tokens_and_keeps_design_source(self):
        request = template_design_catalog("design.gantt/halfyear-6")["example"]
        request["pages"][0]["content"].update(start="2024-12-30", end="2025-01-05", tasks=[
            {"name": "跨年核对", "start": "2024-12-31", "end": "2025-01-02", "owner": "复核组", "progress": 0}])
        author, _ = instantiate_template_design(request)
        # Explicitly replace the built-in style declaration before providing
        # external tokens, as the existing profile contract requires.
        author["brief"].pop("design_profile")
        author["brief"].pop("palette_id")
        before = copy.deepcopy(author)
        _, _, tokens = load_template(tokens=profile_path())
        tokens["font"]["families"]["body"] = "SimSun"
        tokens["font"]["sizes"]["body"] = 20
        tokens["spacing"].update(sm=10, md=22)
        tokens["line"]["hairline"] = 1.5
        tokens["theme"]["slots"].update(accent1="#123456", lt2="#B4C5D6")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            token_path = root / "tokens.json"
            token_path.write_text(json.dumps(tokens), encoding="utf-8")
            build_project(author, root / "built", tokens=token_path, geometry_policy="computed")
            receipt = json.loads((root / "built/engine-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["tokens_sha256"], fingerprint(tokens))
            self.assertEqual(receipt["compiler_files"]["presentation_template_gantt.py"],
                             hashlib.sha256((SCRIPTS / "presentation_template_gantt.py").read_bytes()).hexdigest())
            self.assertEqual(receipt["asset_usage"]["template_designs"], {"design.gantt/halfyear-6": 1})
            scene_path = next((root / "built/layout").glob("*.scene.json"))
            scene = json.loads(scene_path.read_text(encoding="utf-8"))["scene"]
            group = next(n for e in scene["elements"] for n in walk(e)
                         if "template_gantt_report" in n.get("metadata", {}))
            metrics = group["metadata"]["template_gantt_report"]
            self.assertEqual(metrics["style"]["font_family"], "SimSun")
            self.assertEqual(metrics["axis"]["style"]["font_size"], 20)
            self.assertEqual(metrics["column_gap"], 22)
            self.assertEqual(metrics["row_padding"], 10)
            self.assertEqual(metrics["task_rows"][0]["progress"], "0%")
            bar = next(c for c in group["children"] if c["id"].endswith("--tasks-0-duration"))
            rule = next(c for c in group["children"] if c["id"].endswith("--tasks-0-rule"))
            self.assertEqual(bar["fill"], "#123456")
            self.assertEqual(rule["frame"][3], 1.5)
            plot_x, _, plot_width, _ = metrics["plot_frame"]
            self.assertAlmostEqual(bar["frame"][0], metrics["origin"][0] + plot_x + plot_width / 7)
            self.assertAlmostEqual(bar["frame"][2], plot_width * 3 / 7)
        self.assertEqual(author, before)


if __name__ == "__main__":
    unittest.main()
