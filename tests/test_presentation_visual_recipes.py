"""Visual design recipes retain measured replay, discoverability and global colour roles."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "skill-src/how-to-report"
sys.path.insert(0, str(SOURCE / "scripts"))
from report_ppt import read_json
from presentation_recipes import compose_document
from presentation_compiler import build_project
from presentation_library import library, profile_path
from presentation_palette import apply_palette, describe_palette, label_ink, contrast_ratio


class VisualRecipeTests(unittest.TestCase):
    def setUp(self):
        self.request = read_json(SOURCE / "assets/design-system/examples/presentation-ui.json")

    def test_global_spectrum_keeps_type_and_geometry_and_readable_labels(self):
        tokens = read_json(profile_path())
        changed = apply_palette(tokens, "classic")
        for key in tokens.keys() - {"color", "theme"}:
            self.assertEqual(changed[key], tokens[key])
        self.assertEqual(apply_palette(tokens, "classic")["theme"], tokens["theme"])
        palette = describe_palette("classic")
        self.assertEqual(palette["roles"]["body"], "#000000")
        self.assertEqual(palette["roles"]["muted"], "#505050")
        self.assertEqual(len(palette["categorical"]), 6)
        for color in palette["categorical"]:
            self.assertGreaterEqual(contrast_ratio(label_ink(color), color), 4.5)
        self.assertEqual(changed["theme"]["slots"]["accent1"], palette["roles"]["primary"])
        self.assertEqual(changed["color"]["palette"]["categorical"], palette["categorical"])

    def test_registered_designed_candidates_have_own_example_and_real_preview(self):
        for name in ("editorial-pillars", "stage-ribbon", "capability-platform", "report-with-actions"):
            record = library(identifier="recipe." + name)
            self.assertEqual(record["presentation_role"], "designed-composition")
            self.assertIn(name, [p["recipe"] for p in record["example"]["pages"]])
            self.assertTrue(record["executable"])
            self.assertEqual({p["format"] for p in record["preview_refs"]}, {"svg", "png"})
            for preview in record["preview_refs"]:
                self.assertTrue((SOURCE / preview["ref"]).is_file(), preview)
        result = library(kind="template", limit=1)
        self.assertEqual(result["items"][0]["presentation_role"], "structural-template")

    def test_report_chart_table_and_list_export_and_reflow(self):
        import ppt_runtime
        request = read_json(SOURCE / "assets/design-system/examples/report-with-actions.json")
        author = compose_document(request)
        ns = {"c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
              "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
        with tempfile.TemporaryDirectory(prefix="report-actions-") as directory:
            build = Path(directory) / "with-chart"
            build_project(author, build, geometry_policy="computed")
            old_scene = read_json(build / "layout/01_returns.scene.json")["scene"]["elements"]
            chart = next(e for e in old_scene if e["type"] == "chart")
            old_table = next(e for e in old_scene if e["type"] == "table")
            self.assertGreater(old_table["frame"][1], chart["frame"][1] + chart["frame"][3])
            out = Path(directory) / "with-chart.pptx"
            self.assertEqual(ppt_runtime.check_project(build)["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(build, out, build / "tokens.json")["status"], "pass")
            with ZipFile(out) as archive:
                chart_xml = next(n for n in archive.namelist() if n.startswith("ppt/charts/chart") and n.endswith(".xml"))
                chart_data = ET.fromstring(archive.read(chart_xml))
                self.assertIsNotNone(chart_data.find(".//c:legend", ns))
                series = chart_data.findall(".//c:ser", ns)
                self.assertEqual([[int(v.text) for v in s.findall("c:val/c:numRef/c:numCache/c:pt/c:v", ns)]
                                  for s in series], [[6, 8, 4], [18, 8, 4]])
                self.assertTrue(any(n.startswith("ppt/embeddings/") and n.endswith(".xlsx") for n in archive.namelist()))
                slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
                native = slide.find(".//a:tbl", ns)
                self.assertIsNotNone(native)
                rows = native.findall("a:tr", ns)
                self.assertEqual(len(rows), 4)
                short_row_height = int(rows[-1].get("h"))
                self.assertEqual([p.get("algn") for p in rows[1].findall("a:tc/a:txBody/a:p/a:pPr", ns)],
                                 ["l", "r", "r", "l"])
                self.assertTrue(all(p.get("sz") == "1400" for p in native.findall(".//a:rPr", ns)))
                self.assertIn("在提交前展示样例", [t.text for t in slide.findall(".//a:t", ns)])
            slots = author["pages"][0]["recipe_source"]["slots"]
            del slots["chart"]
            slots["table"]["rows"].append(["其他", "1", "3%", "确认申请单号，核对与申请相关的实际交付日期。" * 2])
            new_build = Path(directory) / "without-chart"
            build_project(author, new_build, geometry_policy="computed")
            scene = read_json(new_build / "layout/01_returns.scene.json")["scene"]["elements"]
            self.assertFalse(any(e["type"] == "chart" for e in scene))
            table = next(e for e in scene if e["type"] == "table")
            self.assertEqual(table["frame"][1], chart["frame"][1])
            self.assertGreater(table["frame"][3], old_table["frame"][3])
            out = Path(directory) / "without-chart.pptx"
            self.assertEqual(ppt_runtime.check_project(new_build)["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(new_build, out, new_build / "tokens.json")["status"], "pass")
            with ZipFile(out) as archive:
                self.assertFalse(any(n.startswith("ppt/charts/chart") for n in archive.namelist()))
                slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
                rows = slide.findall(".//a:tbl/a:tr", ns)
                self.assertEqual(len(rows), 5)
                self.assertGreater(int(rows[-1].get("h")), short_row_height)
        for field, invalid in (("series", None), ("series", [3]), ("categories", [])):
            malformed = deepcopy(request)
            malformed["pages"][0]["slots"]["chart"][field] = invalid
            with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                compose_document(malformed)
        request["pages"][0]["slots"]["chart"]["frame"] = [0, 0, 100, 100]
        with self.assertRaisesRegex(ValueError, "frame"):
            compose_document(request)

    def test_native_build_replays_source_after_fact_and_item_change(self):
        import ppt_runtime
        author = compose_document(self.request)
        self.assertTrue(all(page.get("recipe_source") for page in author["pages"]))
        with tempfile.TemporaryDirectory(prefix="visual-recipe-replay-") as directory:
            before, after = Path(directory) / "before", Path(directory) / "after"
            build_project(author, before, geometry_policy="computed")
            first = read_json(before / "layout/03_capability-platform.scene.json")["scene"]
            # Cached frames are deliberately corrupt: computed replay must ignore them.
            for page in author["pages"]:
                page["elements"] = [{"id":page["id"] + "-stale", "type":"shape", "shape":"rect", "frame":[9000,9000,2,2]}]
            author["facts"]["shared-copy"]["value"] = "统一业务对象与专业规则，保留需求、数据、结论之间的对应关系。\n记录权限、版本和修改原因，让评估与执行使用相同的信息。\n将核验过的记录提供给评估、执行和复盘，保留来源与适用边界。"
            author["pages"][0]["recipe_source"]["slots"]["items"].append({"title":"知识复用", "body":"保存有效做法\n注明适用条件\n形成共享经验"})
            receipt = build_project(author, after, geometry_policy="computed")
            self.assertEqual(receipt["pages"][0]["recipe"], {"id":"recipe.editorial-pillars", "evidence":"computed-replay"})
            second = read_json(after / "layout/03_capability-platform.scene.json")["scene"]
            target = "capability-platform--ui-platform--surface"
            old_box = next(e["frame"] for e in first["elements"] if e["id"] == target)
            new_box = next(e["frame"] for e in second["elements"] if e["id"] == target)
            self.assertGreater(new_box[3], old_box[3])
            rebuilt = read_json(after / "layout/01_editorial-pillars.scene.json")["scene"]
            self.assertTrue(any(e["id"].endswith("pillar-title-3-label") for e in rebuilt["elements"]))
            self.assertFalse(any(e["id"].endswith("-stale") for e in rebuilt["elements"]))
            branches = [e for e in second["elements"] if e["type"] == "connector" and "-branch-" in e["id"]]
            self.assertEqual(len(branches), 5)
            self.assertEqual(sum(e["from"].startswith("capability-platform--ui-inputs-") and e["from"].endswith("--surface") for e in branches), 3)
            self.assertEqual(sum(e["to"].startswith("capability-platform--ui-outputs-") and e["to"].endswith("--surface") for e in branches), 2)
            report = read_json(after / "layout/03_capability-platform.report.json")
            self.assertEqual(report["geometry_policy"], "computed")
            self.assertIn("presentation_visual_recipes.py", report["compiler_files"])
            self.assertEqual(ppt_runtime.check_project(after)["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(after, Path(directory) / "replayed.pptx", after / "tokens.json")["status"], "pass")

    def test_contract_rejects_geometry_overrides_overcapacity_and_overflow(self):
        for mutation in ("frame", "font", "capacity", "overflow"):
            request = deepcopy(self.request)
            request["pages"] = [request["pages"][0]]
            slots = request["pages"][0]["slots"]
            if mutation == "frame": slots["items"][0]["frame"] = [0, 0, 100, 100]
            elif mutation == "font": slots["items"][0]["font_size"] = 6
            elif mutation == "capacity": slots["items"] *= 2
            else: slots["items"][0]["body"] = "实际容量溢出必须显式调整内容与分组，不能缩字。" * 160
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                compose_document(request)

    def test_corrected_resource_index_keeps_values_without_fake_comparison(self):
        document = read_json(ROOT / "examples/consulting-explanatory/authors/metric-evidence-columns.json")
        quantities = [fact["value"] for key, fact in document["facts"].items() if ".quantity-" in key]
        self.assertEqual(quantities, ["200", "12", "80", "4", "3"])
        import json
        self.assertNotIn('"chart.column"', json.dumps(document))
        with tempfile.TemporaryDirectory(prefix="resource-lookup-") as directory:
            build_project(document, Path(directory) / "build", geometry_policy="computed")


if __name__ == "__main__":
    unittest.main()
