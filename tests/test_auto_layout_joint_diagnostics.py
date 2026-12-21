"""Measured card space, whole-page rectangles and audience facts stay independent."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_auto_layout as solver
import presentation_preflight as preflight
import report_ppt
from presentation_audience_svg import svg_observations
from presentation_multi_visual import evaluate_quality_gates


def _doc(height=1145, *, mode="under", reverse=False, **gates):
    panel = '<rect x="100" y="200" width="800" height="520" fill="#FFFFFF"/>'
    label = '<text x="500" y="520" font-size="92" fill="#17395B" text-anchor="middle">范围</text>'
    shapes = {
        "under": panel + label,
        "over": label + panel,
        "part": label + panel.replace('width="800"', 'width="300"'),
        "alpha": label + panel.replace('/>', ' fill-opacity="0.5"/>'),
    }
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {height}">'
           f'<rect width="1000" height="{height}" fill="#17395B"/>{shapes[mode]}</svg>')
    items = [
        dict(id="map", block="annotated_figure", focus_role="focal",
             figure=dict(type="canvas_svg", svg=svg), annotations=["样本分区"]),
        dict(id="map--key", block="callout_banner", focus_role="context",
             label="参数", text="水平范围\n垂直范围\n总体比例\n测量位置"),
    ]
    group: dict = dict(id="pair", block="auto_layout", relation="claim_evidence",
                       items=items[::-1] if reverse else items)
    if gates:
        group["quality_gates"] = gates
    page = dict(id="page", kind="layout", intent="analysis",
                blocks=[dict(id="summary", block="slide_header", title="采样窗口", takeaway="边界以实测为准"), group])
    return dict(schema_version="0.1", project_id="qa-density", revision=1, facts={}, sources=[],
                brief=dict(audience="技术验证", palette_id="classic"), pages=[page])

def _equal(plan):
    return next(t for t in plan["trials"] if t["candidate"].get("ratios") == [1, 1])


def _preview(text, *, overlay=False, **page):
    root = ET.fromstring('<svg viewBox="0 0 2000 800">'
                         f'<text x="60" y="180" font-size="20">{text}</text>'
                         '<text id="target" x="70" y="250" font-size="24">字</text>'
                         '</svg>')
    if overlay:
        ET.SubElement(root, "rect", id="mask", x="40", y="195", width="180", height="80", fill="#FFFFFF")
    observed = svg_observations(root, dict(id="p", **page))
    metrics = dict(missing_fields=[], ellipsis=[], conflicts=[], font_min_pt=12, body_min_pt=12,
                   unused_inner=[0, .51], focal_share=.5)
    trial = {}
    solver._assess(trial, dict(valid=True, warnings=[], measurement=metrics, audience_observations=observed,
                               rendered_svg_chars=observed["rendered_svg_chars"]),
                   group=_doc()["pages"][0]["blocks"][1])
    return trial


class JointDiagnosticTests(unittest.TestCase):
    def reject(self, doc, prior=None):
        with self.assertRaises(solver.AutoLayoutError) as caught:
            solver.solve_auto_layout(doc, prior=prior)
        return caught.exception.report

    def test_six_digit_threshold_and_unavailable_measurements(self):
        group = _doc()["pages"][0]["blocks"][1]
        for v in (.45, .450001, .450002, .46):
            with self.subTest(v=v):
                checks = []
                issues = evaluate_quality_gates(group, dict(unused_inner=[0, v]), checks=checks)
                self.assertEqual(bool(issues), v > .450001)
                self.assertEqual((checks[0]["value"], checks[0]["threshold"], checks[0]["tolerance"]),
                                 (v, .45, 1e-6))
                self.assertEqual(checks[0]["item_ids"], ["map--key"])
                if issues:
                    self.assertIn(f"{v:.6f}", issues[0][2])
                    self.assertIn("0.450000", issues[0][2])
                    self.assertIn("0.000001", issues[0][2])
        checks = []
        metrics: dict = dict(unused_inner=[0, 0], inner_space={"map": dict(unused_fraction=None),
                                                              "map--key": dict(unused_fraction=None)})
        self.assertFalse(evaluate_quality_gates(group, metrics, checks=checks))
        self.assertEqual(checks[0]["status"], "not_assessable")
        self.assertIsNone(checks[0]["value"])
        metrics["inner_space"]["map"]["unused_fraction"] = .1
        checks = []
        self.assertFalse(evaluate_quality_gates(group, metrics, checks=checks))
        self.assertEqual(checks[0]["status"], "partial")
        self.assertEqual(checks[0]["unmeasured_item_ids"], ["map--key"])

    def test_reported_decimal_tolerance_boundary_for_each_gate(self):
        # 0.41 + 1e-6 and 0.449999 + 1e-6 both round down as binary floats.
        cases = (
            ("max_unused_inner", .41, .410001, .410002, lambda n: dict(unused_inner=[n])),
            ("min_focal_share", .45, .449999, .449998, lambda n: dict(focal_share=n)),
            ("min_item_share", .45, .449999, .449998, lambda n: dict(item_shares={"small": n})),
            ("max_peer_share_ratio", 1.2, 1.200001, 1.200002,
             lambda n: dict(item_shares={"small": .25, "large": n / 4})),
            ("max_unused_inner", .4100002, .4100012, .41000121, lambda n: dict(unused_inner=[n])),
        )
        for gate, threshold, boundary, beyond, metrics in cases:
            for value, status in ((boundary, "passed"), (beyond, "rejected")):
                with self.subTest(gate=gate, value=value):
                    checks = []
                    errors = evaluate_quality_gates({"quality_gates": {gate: threshold}},
                                                    metrics(value), checks=checks)
                    result, = [c for c in checks if c["gate"] == gate]
                    self.assertEqual(result["status"], status)
                    self.assertEqual(bool(errors), status == "rejected")

    def test_local_and_page_space_move_in_opposite_directions_and_one_step_saves_copy(self):
        _, shorter = solver.solve_auto_layout(_doc(height=1100))
        original = _doc()
        frozen = deepcopy(original)
        author, report = solver.solve_auto_layout(original)
        self.assertEqual(original, frozen)
        plan = report["pages"][0]
        before = _equal(shorter["pages"][0])
        after = _equal(plan)
        self.assertTrue(before["valid"])
        self.assertEqual(after["code"], "inner_void_excess")
        self.assertEqual(after["action"], "rebalance_inner_space_preserving_copy")
        bm, am = before["metrics"], after["metrics"]
        self.assertGreater(am["unused_inner"][1], bm["unused_inner"][1])
        self.assertLess(am["page_space"]["whitespace_ratio"], bm["page_space"]["whitespace_ratio"])
        self.assertTrue(am["page_space"]["advisory_only"])
        card = am["inner_space"]["map--key"]
        self.assertEqual(card["basis"], "child_to_wrapper_area")
        self.assertNotEqual(card["wrapper_id"], card["child_id"])
        x, y, w, h = card["wrapper_xywh"]
        a, b, u, v = card["child_xywh"]
        self.assertEqual(round(1 - u*v/(w*h), 6), card["unused_fraction"])
        self.assertEqual(card["unused_fraction"], am["unused_inner"][1])
        self.assertAlmostEqual(card["gaps_px"]["bottom"], y+h-b-v, places=5)
        self.assertAlmostEqual(card["gaps_px"]["right"], x+w-a-u, places=5)
        self.assertEqual((len(plan["trials"]), plan["feasible_count"]), (6, 1))
        extra = plan["trials"][-1]
        self.assertEqual(extra["width_refinement"]["kind"], "inner_space")
        self.assertEqual(extra["width_refinement"]["item_id"], "map--key")
        self.assertEqual(plan["choice"]["ratios"], [49, 51])
        self.assertEqual(plan["metrics"]["rendered_svg_chars"], am["rendered_svg_chars"])
        self.assertLessEqual(plan["metrics"]["unused_inner"][1], .45)
        self.assertEqual(author["pages"][0]["blocks"][1]["items"], frozen["pages"][0]["blocks"][1]["items"])

    def test_reversed_items_and_new_boundary_use_actual_floor_and_stable_proof(self):
        doc = _doc(1165, reverse=True, min_focal_share=.47)
        author, cold = solver.solve_auto_layout(doc)
        chosen = cold["pages"][0]
        self.assertEqual((len(chosen["trials"]), chosen["choice"]["ratios"]), (7, [53, 47]))
        self.assertEqual(chosen["metrics"]["focal_share"], .47)
        self.assertEqual(chosen["trials"][-2]["code"], "inner_void_excess")
        warm_author, warm = solver.solve_auto_layout(doc, prior=cold)
        self.assertEqual(warm_author, author)
        self.assertEqual(warm["pages"][0]["metrics"], chosen["metrics"])
        self.assertGreater(warm["cache_hits"], 0)
        self.assertEqual(warm["measured"] + warm["cache_hits"], cold["measured"])
        strict = _doc(1165, reverse=True, min_focal_share=.49)
        blocked = self.reject(strict, prior=cold)
        self.assertEqual((blocked["cache_hits"], blocked["deprioritized"]), (0, 0))
        failed = blocked["pages"][0]
        self.assertEqual(failed["trials"][-1]["candidate"]["ratios"], [51, 49])
        step = failed["diagnosis"]["first_step"]
        self.assertEqual((step["code"], step["item_ids"]), ("inner_void_excess", ["map--key"]))
        self.assertNotIn("copy", [t.get("layer") for t in failed["trials"]])
        self.assertNotIn(solver._ACTION["copy"], failed["next_actions"])
        self.assertEqual(self.reject(strict, prior=blocked)["pages"][0]["diagnosis"]["first_step"], step)

    def test_custom_gates_fixed_width_and_unsupported_relation_cannot_be_bypassed(self):
        doc = _doc(min_focal_share=.5, max_unused_inner=.4100002)
        blocked = self.reject(doc)["pages"][0]
        self.assertEqual(len(blocked["trials"]), 5)
        self.assertIn("0.4100002", _equal(blocked)["reason"])
        self.assertTrue(any("0.4100002" in advice for advice in blocked["recovery_plan"]["degrade_options"]))
        self.assertTrue(all("保留原有文字" in item["tip"] for item in blocked["recovery_plan"]["compact_adjustments"]))
        for key, value in (("ratios", [1, 1]), ("relation", "unknown"), ("quality_gates", {"max_unused_inner": float("nan")})):
            with self.subTest(key=key):
                invalid = _doc()
                invalid["pages"][0]["blocks"][1][key] = value
                failure = self.reject(invalid)
                self.assertEqual((failure["code"], failure["measured"]), ("invalid_contract", 0))
        peers = _doc(min_focal_share=.47)
        peers["pages"][0]["blocks"][1]["relation"] = "parallel_compare"
        peer_plan = self.reject(peers)["pages"][0]
        self.assertFalse(any("width_refinement" in trial for trial in peer_plan["trials"]))

    def test_ratio_lock_prevents_refinement_but_unrelated_lock_is_preserved(self):
        locked = _doc()
        locked["locks"] = [{"path": "/pages/0/blocks/1/ratios", "value": [1, 1]}]
        plan = self.reject(locked)["pages"][0]
        self.assertEqual(len(plan["trials"]), 5)
        self.assertEqual(_equal(plan)["code"], "inner_void_excess")
        self.assertTrue(all(t["code"] == "invalid_contract" for t in plan["trials"] if t is not _equal(plan)))
        allowed = _doc()
        allowed["locks"] = [{"path": "/brief/audience", "value": "技术验证"}]
        author, _ = solver.solve_auto_layout(allowed)
        self.assertEqual(author["locks"], allowed["locks"])
        self.assertEqual(author["pages"][0]["blocks"][1]["ratios"], [49, 51])

    def test_engine_changes_invalidate_same_process_receipts(self):
        for layout, installed in (("skill-src/how-to-report", False), ("skills/how-to-report", True),
                                  ("skill-src/renamed", True)):
            with self.subTest(layout=layout), TemporaryDirectory() as folder:
                main = Path(folder).resolve() / layout
                scripts = main / "scripts"
                shared = main.parent / "shared/scripts"
                runtime = main / "runtime/ppt-engine/scripts"
                for where in (scripts, shared, runtime):
                    where.mkdir(parents=True)
                if installed:
                    (scripts / "write_boundary.py").touch()
                helper = (scripts if installed else shared) / "pptx_copy_rules.py"
                # Point both the fingerprint and its shared-script resolver at the same tree.
                with (patch.object(preflight, "__file__", str(scripts / "presentation_preflight.py")),
                      patch.multiple(report_ppt, SCRIPT_ROOT=scripts, SKILL_ROOT=main)):
                    digests = [solver._runtime({})]
                    for src in (scripts / "entry.py", helper, runtime / "font_advances.json"):
                        src.write_text("{}", encoding="utf-8")
                        digests.append(solver._runtime({}))
                    self.assertEqual(len(set(digests)), 4)
                    if installed:
                        (shared / helper.name).write_text("# unrelated", encoding="utf-8")
                        self.assertEqual(solver._runtime({}), digests[-1])

    def test_layer_order_and_opacity_control_visibility_without_reducing_count(self):
        counts = set()
        for mode in ("under", "part", "alpha", "over"):
            with self.subTest(mode=mode):
                doc = _doc(height=1100, mode=mode)
                if mode == "over":
                    report = self.reject(doc)
                    plan = report["pages"][0]
                    self.assertEqual(plan["diagnosis"]["first_step"]["code"], "text_frame_occluded")
                    self.assertEqual(_equal(plan)["code"], "text_frame_occluded")
                    self.assertEqual(plan["feasible_count"], 0)
                    wider = self.reject(_doc(mode=mode))["pages"][0]
                    self.assertEqual(len(wider["trials"]), 5)
                    self.assertIn("inner_void_excess", [b["code"] for b in _equal(wider)["additional_blockers"]])
                else:
                    _, report = solver.solve_auto_layout(doc)
                facts = _equal(report["pages"][0])["metrics"]["audience_observations"]
                self.assertEqual(bool(facts["occlusions"]), mode == "over")
                counts.add(facts["rendered_svg_chars"])
        self.assertEqual(len(counts), 1)

    def test_copy_exceptions_and_occlusions_are_independent(self):
        for chars in (200, 201, 260, 261):
            with self.subTest(chars=chars):
                trial = _preview("字" * (chars - 1), overlay=True,
                                 metadata={"block": "ui.form_template"}, verbatim_artifact="true")
                self.assertEqual(trial["metrics"]["rendered_svg_chars"], chars)
                self.assertEqual(trial["code"], "text_frame_occluded")
                self.assertEqual([b["code"] for b in trial["additional_blockers"]],
                                 (["copy_budget"] if chars > 200 else []) + ["inner_void_excess"])
                self.assertTrue(solver._width_blocked(trial))
        for override in (dict(verbatim_artifact=True), dict(blocks=[dict(block="ui.form_template")])):
            trial = _preview("字" * 220, overlay=True, **override)
            self.assertEqual(trial["code"], "text_frame_occluded")
            self.assertEqual([b["code"] for b in trial["additional_blockers"]], ["inner_void_excess"])
        self.assertEqual(_preview("sample " * 40)["code"], "inner_void_excess")
        trial = _preview("字" * 201)
        self.assertEqual(trial["code"], "copy_budget")
        self.assertTrue(solver._width_blocked(trial))


if __name__ == "__main__":
    unittest.main()
