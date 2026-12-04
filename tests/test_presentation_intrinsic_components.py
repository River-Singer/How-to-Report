"""Natural component height must match real rendering at the allocated width."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(SCRIPTS))

from presentation_composition import measure_component_intrinsic, expand_page
from presentation_layout import lower_layout_page, LayoutError
from presentation_preflight import preflight_document
from report_ppt import load_template


def components():
    return [
        {"component": "partition", "total": 100, "total_label": "总人数", "unit": "人", "segments": [
            {"id": "used", "value": 40, "label": "已启用并完成实际任务的员工", "detail": "Current enabled employees"},
            {"id": "open", "value": 60, "label": "尚待确认实际工作场景的员工", "detail": "Longer English detail with several words"}]},
        {"component": "comparison", "baseline_id": "base", "rows": [
            {"id": "base", "value": 42, "label": "月度可用预算与统计基准", "detail": "Monthly available budget for the same scope"},
            {"id": "actual", "value": 58, "label": "本期实际使用情况与待确认范围", "detail": "同一期间与统计口径"}]},
        {"component": "paragraph-flow", "style": {"paragraph_gap": 13, "insets": [7, 8, 9, 10]}, "paragraphs": [
            {"id": "first", "runs": [{"text": "含有加粗重点的中文论据与完整条件，", "weight": 700}, {"text": "只观察已经验证的事实。"}]},
            {"id": "second", "text": "Long English statements retain their original content and font size when the column becomes narrower."}]},
        {"component": "evidence-map", "columns": ["观察证据", "业务判断", "建议动作"], "rows": [
            {"id": "one", "evidence": "业务员工的当前使用情况仍需确认", "meaning": "需确认同一期间的实际业务差异", "action": "先检查使用障碍再确定具体动作"},
            {"id": "two", "evidence": "Observed data has a defined scope", "meaning": "Interpret the evidence within that scope", "action": "Verify the proposed next step"}]}]


def author(element, width=1100, height=None, intrinsic=True):
    leaf = {"id": "measured", "type": "leaf", "element": {"type": "component", **copy.deepcopy(element)}}
    if intrinsic:
        leaf["sizing"] = "intrinsic"
    if height is not None:
        leaf["height"] = height
    return {"schema_version": "0.1", "project_id": "measured-components", "revision": 1,
            "brief": {}, "sources": [], "facts": {}, "pages": [{"id": "page", "kind": "layout", "job": "Test natural component sizing",
                "layout_version": "0.1", "layout": {"id": "body", "type": "column", "width": width, "children": [leaf]}}]}


class IntrinsicComponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template()

    def test_width_sensitive_actual_renderer_bounds_and_unchanged_type(self):
        for component in components():
            with self.subTest(component=component["component"]):
                measurements = []
                for width in (1000, 650):
                    element = {"type": "component", **component}
                    original = copy.deepcopy(element)
                    metrics = measure_component_intrinsic(element, {}, self.tokens, width)
                    self.assertEqual(element, original)
                    self.assertEqual(metrics, measure_component_intrinsic(element, {}, self.tokens, width))
                    measurements.append(metrics["natural_height"])
                    document = author(component, width)
                    page = document["pages"][0]
                    scene, report = lower_layout_page(page, {}, [1280, 1500], self.tokens)
                    node = next(n for n in report["nodes"] if n["id"] == "measured")
                    self.assertAlmostEqual(node["frame"][3], metrics["natural_height"], places=5)
                    group = expand_page(scene, {}, [1280, 1500], self.tokens)["elements"][0]
                    for child in group["children"]:
                        if "frame" in child:
                            x, y, w, h = child["frame"]
                            self.assertLessEqual(x+w, width+.01)
                            self.assertLessEqual(y+h, node["frame"][3]+.01)
                        if child["type"] == "text":
                            self.assertGreaterEqual(child["style"]["font_size"], 12)
                    # The actual renderer performs a second independent fit check.
                    result = preflight_document(document)
                    self.assertTrue(result["valid"], result)
                self.assertGreater(measurements[1], measurements[0])

    def test_notes_retain_complete_bottom_envelope(self):
        for component in components():
            if component["component"] == "paragraph-flow":
                continue
            with self.subTest(component=component["component"]):
                component["note"] = "完整统计范围与条件保留。Long English note with full assumptions."
                document = author(component, 1000)
                result = preflight_document(document)
                self.assertTrue(result["valid"], result)
                measured = next(n for n in result["pages"][0]["layout"]["nodes"] if n["id"] == "measured")
                self.assertGreater(measured["component_intrinsic"]["metrics"]["note_height"], 0)

    def test_intrinsic_note_envelope_respects_all_vertical_anchors(self):
        from presentation_svg import runtime_helpers
        from presentation_typography import measure_text_block
        helpers = runtime_helpers()
        from text_measure import text_box
        for anchor in ("top", "middle", "bottom"):
            for inset in (0, 6):
                with self.subTest(anchor=anchor, inset=inset):
                    component = components()[0]
                    component.update(note="完整范围与条件。Complete condition.",
                        style={"vertical_anchor": anchor, "insets": [0, 0, 0, inset]})
                    page = author(component, 1000)["pages"][0]
                    scene, _ = lower_layout_page(page, {}, [1280, 720], self.tokens)
                    group = expand_page(scene, {}, [1280, 720], self.tokens)["elements"][0]
                    note = next(child for child in group["children"] if child["id"].endswith("--note"))
                    x, y, width, height = note["frame"]
                    style = note["style"]
                    left, top, right, bottom = style["insets"]
                    measured = measure_text_block(note["text"], width-left-right, style, helpers)
                    free = height-top-bottom-measured["height"]
                    offset = {"top": 0, "middle": free/2, "bottom": free}[anchor]
                    envelope = text_box(x=x+left, baseline_y=y+top+offset+measured["baselines"][-1],
                        size=style["font_size"], lines=1, dy=style["font_size"]*style["line_height"],
                        width=max(measured["widths"]), anchor="start")
                    _, group_y, _, group_height = group["metadata"]["component_frame"]
                    self.assertLessEqual(envelope["bottom"], group_y+group_height+.001)

    def test_explicit_too_short_reports_exact_deficit_and_nonintrinsic_is_checked(self):
        component = components()[0]
        measured = measure_component_intrinsic({"type": "component", **component}, {}, self.tokens, 1000)
        for intrinsic in (True, False):
            with self.subTest(intrinsic=intrinsic):
                result = preflight_document(author(component, 1000, 50, intrinsic=intrinsic))
                self.assertFalse(result["valid"])
                diagnostic = result["pages"][0]["diagnostic"]
                self.assertEqual(diagnostic["node_id"], "measured")
                self.assertEqual(diagnostic["axis"], "y")
                self.assertAlmostEqual(diagnostic["required"]-diagnostic["available"], diagnostic["overflow_px"])
                self.assertGreater(diagnostic["required"], 50)
        self.assertTrue(preflight_document(author(component, 1000, measured["natural_height"]+30))["valid"])

    def test_unbreakable_label_and_invalid_uniform_mix_reject(self):
        component = components()[0]
        component["segments"][0]["label"] = "UnbreakableIdentifier" * 30
        narrow = preflight_document(author(component, 650))
        self.assertFalse(narrow["valid"])
        self.assertEqual(narrow["pages"][0]["diagnostic"]["axis"], "x")
        self.assertGreater(narrow["pages"][0]["diagnostic"]["overflow_px"], 0)
        document = author(components()[2])
        leaf = document["pages"][0]["layout"]["children"][0]
        document["pages"][0]["layout"] = {"id": "grid", "type": "grid", "columns": [{"fr": 1}],
                                             "uniform_components": True, "children": [leaf]}
        result = preflight_document(document)
        self.assertFalse(result["valid"])
        self.assertIn("progress-ring", result["pages"][0]["error"])

    def test_profile_floor_cannot_be_bypassed_by_preflight(self):
        from presentation_library import profile_identity
        component = components()[2]
        component["style"]["font_size"] = 8
        document = author(component)
        document["brief"]["design_profile"] = profile_identity("report-14pt")
        result = preflight_document(document)
        self.assertFalse(result["valid"])
        self.assertEqual(result["pages"][0]["diagnostic"]["code"], "typography_minimum_font")

    def test_preflight_rejects_page_contracts_that_normal_build_rejects(self):
        from presentation_compiler import build_project
        for field, value, message in (("kind", "unsupported", "unsupported page kind"),
                                      ("id", "colon:page", "safe stable filename")):
            document = author(components()[2])
            document["pages"][0][field] = value
            with self.subTest(field=field), tempfile.TemporaryDirectory() as folder:
                result = preflight_document(document)
                self.assertFalse(result["valid"], result)
                self.assertIn(message, result["pages"][0]["error"])
                with self.assertRaisesRegex(ValueError, message):
                    build_project(document, Path(folder)/"compiled", geometry_policy="computed")
                self.assertFalse((Path(folder)/"compiled").exists())

    def test_invalid_intrinsic_paragraphs_return_structured_diagnostics(self):
        invalid = ([42], [], [{"id": "p", "runs": []}], [{"id": "p", "text": "Both", "runs": None}])
        for paragraphs in invalid:
            with self.subTest(paragraphs=paragraphs):
                result = preflight_document(author({"component": "paragraph-flow", "paragraphs": paragraphs}))
                self.assertFalse(result["valid"], result)
                self.assertEqual(result["pages"][0]["diagnostic"]["node_id"], "measured")
                self.assertIn("paragraph", result["pages"][0]["error"])

    def test_preflight_rejects_profile_changes_during_measurement(self):
        from presentation_library import profile_identity, profile_path
        document = author(components()[2])
        document["brief"]["design_profile"] = profile_identity()
        original = profile_path().read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder)/"tokens.json"
            profile.write_bytes(original)

            def change_profile(*args, **kwargs):
                result = lower_layout_page(*args, **kwargs)
                profile.write_bytes(original+b" ")
                return result

            with patch("presentation_library.profile_path", return_value=profile), patch(
                    "presentation_layout.lower_layout_page", side_effect=change_profile):
                with self.assertRaisesRegex(ValueError, "profile bytes changed during preflight"):
                    preflight_document(document)

    def test_cli_preflight_no_build_and_selected_page_and_failure_report(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            document = author(components()[2])
            bad = copy.deepcopy(document["pages"][0])
            bad["id"] = "too-short"
            bad["layout"]["id"] = "bad-body"
            bad["layout"]["children"][0]["id"] = "bad-measured"
            bad["layout"]["children"][0]["height"] = 1
            document["pages"].append(bad)
            source = base / "author.json"
            source.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
            command = [sys.executable, "-B", str(SCRIPTS / "report_engine.py"), "layout-preflight", "--input", str(source)]
            result = subprocess.run(command+["--page", "page"], cwd=base, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            report = json.loads(result.stdout)
            self.assertEqual(len(report["pages"]), 1)
            self.assertIn("render_validation", report["pages"][0]["timings_ms"])
            self.assertEqual(list(base.iterdir()), [source])
            result = subprocess.run(command+["--output", str(base/"report.json")], cwd=base, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
            self.assertFalse(json.loads((base/"report.json").read_text(encoding="utf-8"))["valid"])

    def test_native_build_all_four_components_passes_runtime_text_bounds(self):
        from presentation_compiler import build_project
        import ppt_runtime
        document = author(components()[0], 1100)
        document["pages"] = []
        for index, component in enumerate(components()):
            if component["component"] != "paragraph-flow":
                component["note"] = "完整条件与口径保留"
            page = author(component, 1100)["pages"][0]
            page["id"] = f"page-{index}"
            page["layout"]["id"] = f"body-{index}"
            page["layout"]["children"][0]["id"] = f"component-{index}"
            document["pages"].append(page)
        expected = preflight_document(document)
        self.assertTrue(expected["valid"], expected)
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            receipt = build_project(document, base/"compiled", geometry_policy="computed")
            check = ppt_runtime.check_project(base/"compiled")
            self.assertEqual(check["status"], "pass", check)
            for record in check["files"]:
                self.assertFalse(any("data-pptx-bounds" in warning for warning in record["warnings"]), record)
            for page, preview in zip(receipt["pages"], expected["pages"]):
                actual = json.loads((base/"compiled"/page["layout"]["report_ref"]).read_text(encoding="utf-8"))["report"]
                self.assertEqual(actual, preview["layout"])
            native = ppt_runtime.export_project(base/"compiled", base/"result.pptx", base/"compiled/tokens.json")
            self.assertEqual(native["status"], "pass", native)


if __name__ == "__main__":
    unittest.main()
