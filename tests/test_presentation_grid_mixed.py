"""Mixed registered charts, topology and local image groups use normal grid CLI."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "skill-src/how-to-report"
sys.path[:0] = [str(SOURCE / "scripts"), str(PROJECT / "skill-src/shared/scripts")]
from presentation_grid_planner import GridPlanningError, plan_grid_document
from report_ppt import read_json


def nodes(tree):
    yield tree
    for child in tree.get("children", []):
        yield from nodes(child)


def request():
    cycle = {"id": "cycle", "aspect_ratio": 1, "element": {
        "type": "component", "component": "topology", "layout": "cycle", "variant": "arrow-ring",
        "nodes": [{"id": f"stage-{i}", "label": label} for i, label in enumerate(["观察", "行动", "复核"])]}}
    charts = [{"id": name, "aspect_ratio": 1, "element": {"type": "chart", "asset": f"chart.{name}",
        "data": {"categories": ["A", "B", "C"], "series": [{"name": "Synthetic", "values": [25, 50, 100]}]},
        "options": {}}} for name in ("lollipop", "line")]
    icon_text = {"id": "icon-caption", "layout": {"type": "grid", "columns": [{"fr": 1}, {"fr": 20}], "gap": 12,
        "children": [{"id": "icon", "type": "leaf", "aspect_ratio": 1,
                      "element": {"type": "image", "path": "assets/templates/business-blue-v1/icons/ppt-icons-p02-shape-38.svg", "fit": "contain"}},
                     {"id": "caption", "type": "leaf", "element": {"type": "text", "role": "body",
                      "text": "合成数据：循环表达工作顺序，两图分别表达类别数量与顺序变化。"}}]}}
    groups = [{"id": f"group-{i}", "role": "peer", "blocks": [block]}
              for i, block in enumerate([cycle, *charts, icon_text])]
    return {"grid_request_version": "0.1", "project_id": "mixed-grid-test", "pages": [
        {"id": "mixed", "title": "循环、注册图表和图标混排", "patterns": ["grid.G10"], "groups": groups,
         "bands": [[g["id"] for g in groups[:3]], [groups[3]["id"]]]}]}


class MixedGridTests(unittest.TestCase):
    def test_ratio_component_and_registered_charts_keep_native_contracts(self):
        source = request()
        original = deepcopy(source)
        author, report = plan_grid_document(source, asset_root=SOURCE)
        self.assertEqual(source, original)
        leaves = {node["id"]: node for node in nodes(author["pages"][0]["layout"]) if node["type"] == "leaf"}
        self.assertEqual(leaves["cycle"]["aspect_ratio"], 1)
        self.assertNotIn("sizing", leaves["cycle"])
        self.assertEqual([leaves[key]["element"]["asset"] for key in ("lollipop", "line")], ["chart.lollipop", "chart.line"])
        self.assertNotIn("frame", leaves["cycle"]["element"])
        self.assertEqual(leaves["icon"]["element"]["path"], original["pages"][0]["groups"][3]["blocks"][0]["layout"]["children"][0]["element"]["path"])
        winner = next(c for c in report["pages"][0]["candidates"] if c.get("score") == report["pages"][0]["selected"]["score"])
        measured = {node["id"]: node for node in winner["layout_report"]["nodes"]}
        self.assertAlmostEqual(measured["cycle"]["frame"][2], measured["cycle"]["frame"][3], places=5)
        self.assertLess(measured["icon"]["frame"][2], measured["caption"]["frame"][2]/10)
        again, _ = plan_grid_document(source, asset_root=SOURCE)
        self.assertEqual(author, again)

    def test_explicit_ratio_overrides_default_intrinsic_and_absent_topology_contract_is_clear(self):
        source = request()
        block = source["pages"][0]["groups"][0]["blocks"][0]
        block["element"] = {"type": "component", "component": "progress-ring", "value": 25, "total": 100, "label": "比例"}
        author, _ = plan_grid_document(source, asset_root=SOURCE)
        leaf = next(n for n in nodes(author["pages"][0]["layout"]) if n["id"] == "cycle")
        self.assertNotIn("sizing", leaf)
        del block["aspect_ratio"]
        author, _ = plan_grid_document(source, asset_root=SOURCE)
        leaf = next(n for n in nodes(author["pages"][0]["layout"]) if n["id"] == "cycle")
        self.assertEqual(leaf["sizing"], "intrinsic")
        source = request()
        del source["pages"][0]["groups"][0]["blocks"][0]["aspect_ratio"]
        with self.assertRaisesRegex(ValueError, "cycle: component 'topology' has no intrinsic contract; declare its aspect_ratio"):
            plan_grid_document(source, asset_root=SOURCE)

    def test_invalid_ratio_nested_geometry_duplicate_ids_and_sizing_conflict_fail(self):
        for mode in (0, -1, True, "1", float("inf"), float("nan"), "frame", "duplicate", "conflict"):
            source = request()
            subtree = source["pages"][0]["groups"][3]["blocks"][0]["layout"]
            if mode == "frame":
                subtree["children"][0]["element"]["frame"] = [0, 0, 32, 32]
            elif mode == "duplicate":
                subtree["children"][0]["id"] = "cycle"
            elif mode == "conflict":
                subtree["children"][0]["sizing"] = "intrinsic"
            else:
                source["pages"][0]["groups"][0]["blocks"][0]["aspect_ratio"] = mode
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                plan_grid_document(source, asset_root=SOURCE)

    def test_topology_content_failure_preserves_component_diagnostic(self):
        source = request()
        source["pages"][0]["groups"][0]["blocks"][0]["element"]["nodes"][0]["label"] = "保留全部必要条件" * 100
        with self.assertRaises(GridPlanningError) as caught:
            plan_grid_document(source, asset_root=SOURCE)
        failures = [c for c in caught.exception.report["pages"][0]["candidates"] if c["status"] == "fail"]
        self.assertTrue(any(c["diagnostic"].get("reason") == "text_overflow" for c in failures))

    def test_cli_missing_ratio_names_component_without_partial_author(self):
        source = request()
        del source["pages"][0]["groups"][0]["blocks"][0]["aspect_ratio"]
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base/"request.json").write_text(json.dumps(source), encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(SOURCE/"scripts/report_engine.py"), "grid-compose",
                "--input", str(base/"request.json"), "--output", str(base/"author.json"), "--report", str(base/"grid.json")],
                cwd=base, capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, 1)
            self.assertIn("cycle: component 'topology' has no intrinsic contract; declare its aspect_ratio", json.loads(run.stderr)["error"])
            self.assertFalse((base/"author.json").exists())

    def test_deep_nested_json_rejects_before_copy_without_partial_author(self):
        child = {"id": "last", "type": "leaf", "element": {"type": "text", "text": "Preserved text"}}
        for index in range(300):
            child = {"id": f"deep-{index}", "type": "column", "children": [child]}
        child.pop("id")
        source = {"grid_request_version": "0.1", "project_id": "bounded-grid", "pages": [
            {"id": "page", "title": "Bounded layout", "patterns": ["grid.G01"], "groups": [
                {"id": "group", "role": "flow", "blocks": [{"id": "block", "layout": child}]}]}]}
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base/"request.json").write_text(json.dumps(source), encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(SOURCE/"scripts/report_engine.py"), "grid-compose",
                "--input", str(base/"request.json"), "--output", str(base/"author.json"), "--report", str(base/"grid.json")],
                cwd=base, capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, 1)
            self.assertNotIn("Traceback", run.stderr)
            self.assertIn("depth 12", json.loads(run.stderr)["error"])
            self.assertFalse((base/"author.json").exists())
            self.assertFalse((base/"grid.json").exists())

    def test_nested_leaf_cannot_hide_children(self):
        source = request()
        nested = source["pages"][0]["groups"][3]["blocks"][0]["layout"]["children"][0]
        nested["children"] = [{"id": "hidden", "type": "leaf", "element": {"type": "text", "text": "Must not be dropped"}}]
        with self.assertRaisesRegex(ValueError, "nested leaf cannot have children"):
            plan_grid_document(source, asset_root=SOURCE)

    def test_normal_cli_mixed_registered_assets_build_and_native_export(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            source = base/"request.json"
            source.write_text(json.dumps(request(), ensure_ascii=False), encoding="utf-8")
            def cli(*args):
                run = subprocess.run([sys.executable, "-B", str(SOURCE/"scripts/report_engine.py"), *map(str, args)],
                                     cwd=base, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, 0, run.stderr or run.stdout)
                return json.loads(run.stdout)
            cli("grid-compose", "--input", source, "--output", base/"author.json", "--report", base/"grid.json", "--assets", SOURCE)
            preflight = cli("layout-preflight", "--input", base/"author.json", "--assets", SOURCE)
            self.assertTrue(preflight["valid"])
            built = cli("build", "--input", base/"author.json", "--output", base/"build", "--assets", SOURCE,
                        "--geometry-policy", "computed", "--pptx", base/"result.pptx")
            self.assertEqual(built["check_status"], "pass")
            self.assertEqual(built["inspection"]["status"], "pass")
            receipt = read_json(base/"build/engine-receipt.json")
            layout_scene = read_json(base/"build"/receipt["pages"][0]["layout"]["scene_ref"])
            serialized = json.dumps(layout_scene)
            self.assertIn('"asset": "chart.lollipop"', serialized)
            self.assertIn('"asset": "chart.line"', serialized)
            self.assertIn('"variant": "arrow-ring"', serialized)
            with ZipFile(base/"result.pptx") as pptx:
                xml = ET.fromstring(pptx.read("ppt/slides/slide1.xml"))
                ns = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main", "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
                self.assertGreater(len(xml.findall(".//a:custGeom", ns)), 3)
                self.assertTrue(xml.findall(".//p:pic", ns))


if __name__ == "__main__":
    unittest.main()
