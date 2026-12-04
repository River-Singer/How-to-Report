"""Actual-parent Gantt measurement, source identity and normal CLI integration."""
import copy
from datetime import date
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src/how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "skill-src/shared/scripts")]
from presentation_template_gantt import measure_gantt, lower_gantt
from presentation_template_designs import template_design_catalog, instantiate_template_design, instantiate_template_design_block
from presentation_library import profile_path
from presentation_layout import lower_layout_page
from presentation_composition import expand_page
from report_ppt import load_template, TemplateInputError, DEFAULT_TEMPLATE


def element(**values):
    return {"id": "schedule", "type": "component", "component": "template-gantt", "variant": "annual-12",
            "start": "2026-01-01", "end": "2026-12-31", "tasks": [
                {"name": "调查与验证", "owner": "甲组", "start": "2026-01-03", "end": "2026-03-31", "progress": 20}], **values}


def walk(node):
    yield node
    for child in node.get("children", []):
        yield from walk(child)


class TemplateGanttTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template(tokens=profile_path("report-14pt"))

    def test_axis_remeasures_at_parent_width_and_font_without_mutating_author(self):
        item = element()
        before = copy.deepcopy(item)
        wide = measure_gantt(item, {}, self.tokens, 2000)["metrics"]
        narrow = measure_gantt(item, {}, self.tokens, 800)["metrics"]
        self.assertEqual(wide["axis"]["granularity"], "month")
        self.assertEqual(narrow["axis"]["granularity"], "quarter")
        bigger = copy.deepcopy(self.tokens)
        bigger["font"]["sizes"]["body"] *= 2
        changed = measure_gantt(item, {}, bigger, 2000)["metrics"]
        self.assertEqual(changed["axis"]["granularity"], "quarter")
        self.assertGreater(changed["task_rows"][0]["height"], wide["task_rows"][0]["height"])
        self.assertEqual(item, before)

    def test_bar_axis_and_header_share_calendar_plot_through_leap_day(self):
        item = element(start="2024-02-27", end="2024-03-03", tasks=[
            {"name": "闰日工作", "start": "2024-02-29", "end": "2024-02-29"}])
        measured = measure_gantt(item, {}, self.tokens, 1400)
        m, row = measured["metrics"], measured["metrics"]["task_rows"][0]
        x, _, width, _ = m["plot_frame"]
        self.assertEqual(m["axis_origin"][0], x)
        self.assertEqual(m["axis"]["width"], width)
        self.assertEqual(row["ordinal_end_exclusive"] - row["ordinal_start"], 1)
        self.assertAlmostEqual(row["bar_frame"][0], x+width*2/6)
        self.assertAlmostEqual(row["bar_frame"][2], width/6)
        for tick in m["axis"]["ticks"]:
            self.assertAlmostEqual(tick["x"], width*(tick["ordinal"]-m["ordinal_start"])/6)
        group = lower_gantt({**item, "frame": [30, 40, 1400, measured["natural_height"]]}, {}, [1600, 900], self.tokens)
        bar = next(c for c in group["children"] if c["id"] == "schedule--tasks-0-duration")
        self.assertAlmostEqual(bar["frame"][0], 30 + x + width*2/6)
        self.assertFalse(any(c.get("type") == "table" for c in group["children"]))

    def test_hidden_fields_do_not_fabricate_progress_or_change_three_columns(self):
        a = measure_gantt(element(), {}, self.tokens, 1000)["metrics"]
        item = element(show_owner=False, show_progress=False)
        b = measure_gantt(item, {}, self.tokens, 1000)["metrics"]
        self.assertEqual(a["column_widths"], b["column_widths"])
        self.assertEqual(b["task_rows"][0]["owner"], "")
        self.assertEqual(b["task_rows"][0]["progress"], "")
        self.assertIsNone(b["task_rows"][0]["progress_frame"])
        empty = measure_gantt(element(tasks=[]), {}, self.tokens, 1000)
        self.assertEqual(empty["metrics"]["task_rows"], [])
        self.assertEqual(empty["natural_height"], empty["metrics"]["header_height"])

    def test_explicit_bad_data_and_insufficient_width_are_refused(self):
        for mutation in ({"axis_unit": "month"}, {"show_owner": 1}, {"variant": []},
                         {"start": "2026-01-01", "end": "2026-01-01"},
                         {"tasks": [{"name": "x", "start": "2025-01-01", "end": "2026-03-01"}]},
                         {"tasks": [{"name": "x", "start": "2026-01-01", "end": "2026-03-01", "progress": True}]},
                         {"tasks": [element()["tasks"][0]]*7}):
            with self.subTest(mutation=mutation), self.assertRaises(TemplateInputError):
                measure_gantt(element(**mutation), {}, self.tokens, 1000)
        with self.assertRaisesRegex(TemplateInputError, "no readable"):
            measure_gantt(element(), {}, self.tokens, 400)
        item = element(tasks=[{"name": "详细调查"*6, "owner": "长名称"*5, "start": "2026-01-01", "end": "2026-03-01"}])
        short = measure_gantt(element(), {}, self.tokens, 800)
        long = measure_gantt(item, {}, self.tokens, 800)
        self.assertGreater(long["natural_height"], short["natural_height"])
        with self.assertRaisesRegex(TemplateInputError, "requires"):
            lower_gantt({**item, "frame": [0, 0, 800, 20]}, {}, [1280, 720], self.tokens)

    def test_template_source_mappings_point_to_emitted_objects(self):
        request = template_design_catalog("design.gantt/annual-12")["example"]
        request["pages"][0]["content"].update({k: v for k, v in element().items() if k in {"start", "end", "tasks"}})
        author, report = instantiate_template_design(request)
        page = author["pages"][0]
        scene, _ = lower_layout_page(page, {}, [1280, 720], self.tokens)
        expanded = expand_page(scene, {}, [1280, 720], self.tokens)
        ids = {node["id"] for root in expanded["elements"] for node in walk(root)}
        for mapping in report["pages"][0]["mappings"]:
            self.assertIn(mapping["after_id"], ids)
        self.assertEqual(page["template_design_source"]["source_id"], "template.gantt/annual-12")
        self.assertTrue(all("frame" not in n for n in walk(page["layout"])))

    def test_block_defers_measurement_until_real_container(self):
        request = template_design_catalog("design.gantt/halfyear-6")["block_example"]
        request["content"].update({k: v for k, v in element().items() if k in {"start", "end", "tasks"}})
        block, report = instantiate_template_design_block(request)
        self.assertEqual(report["geometry"], "not_measured_parent_width")
        leaf = next(n for n in walk(block["layout"]) if n.get("element", {}).get("component") == "template-gantt")
        self.assertEqual(leaf["sizing"], "intrinsic")
        self.assertNotIn("frame", leaf)
        axes = []
        for width in (2000, 800):
            root = {**copy.deepcopy(block["layout"]), "id": "parent"}
            page = {"id": "page", "kind": "layout", "layout_version": "0.1", "layout": root}
            _, actual = lower_layout_page(page, {}, [width, 1200], self.tokens)
            node = next(n for n in actual["nodes"] if n.get("component_intrinsic", {}).get("component") == "template-gantt")
            axes.append(node["component_intrinsic"]["metrics"]["axis"]["granularity"])
        self.assertEqual(axes, ["month", "quarter"])

    def test_normal_cli_design_and_grid_block_preserve_source_and_computed_scene(self):
        original = DEFAULT_TEMPLATE / "templates/page-catalog.json"
        digest = hashlib.sha256(original.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def write(name, value):
                path = root/name
                path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
                return path
            def cli(*args):
                result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPTS/"report_engine.py"), *map(str,args)],
                                        cwd=root, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            req = template_design_catalog("design.gantt/halfyear-6")["example"]
            req["pages"][0]["content"].update(start="2026-01-01", end="2026-06-30", tasks=element()["tasks"])
            cli("design-compose", "--input", write("request.json", req), "--output", root/"author.json", "--report", root/"design-report.json")
            cli("build", "--input", root/"author.json", "--output", root/"built", "--geometry-policy", "computed")
            br = template_design_catalog("design.gantt/halfyear-6")["block_example"]
            br["content"] = req["pages"][0]["content"]
            cli("design-block", "--input", write("br.json", br), "--output", root/"block.json", "--report", root/"block-report.json")
            block = json.loads((root/"block.json").read_text(encoding="utf-8"))
            grid = {"grid_request_version": "0.1", "project_id": "template-grid", "pages": [{"id": "plan", "title": "技术甘特",
                    "patterns": ["grid.G01"], "groups": [{"id": "schedule", "role": "peer", "blocks": [block]}]}]}
            cli("grid-compose", "--input", write("grid.json",grid), "--output", root/"grid-author.json", "--report",root/"grid-report.json")
            cli("build", "--input",root/"grid-author.json","--output",root/"grid-built","--geometry-policy","computed")
            for target in ("built", "grid-built"):
                receipt = json.loads((root/target/"engine-receipt.json").read_text(encoding="utf-8"))
                self.assertEqual(receipt["asset_usage"]["template_designs"], {"design.gantt/halfyear-6": 1})
                scenes = list((root/target/"layout").glob("*.scene.json"))
                self.assertEqual(len(scenes), 1)
                scene = json.loads(scenes[0].read_text(encoding="utf-8"))["scene"]
                group = next(n for e in scene["elements"] for n in walk(e) if "template_gantt_report" in n.get("metadata", {}))
                report = group["metadata"]["template_gantt_report"]
                self.assertEqual(report["axis"]["granularity"], "month")
                duration = next(c for c in group["children"] if c["id"].endswith("--tasks-0-duration"))
                self.assertEqual(duration["fill"], "#333F48")
        self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
