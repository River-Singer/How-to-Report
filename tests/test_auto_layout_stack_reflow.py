"""Measured chart/diagram stack retries and standalone replay."""
from copy import deepcopy
import hashlib
import json
import math
import unittest
from unittest.mock import patch

from test_auto_layout_stack_height import SOURCE, _doc
import presentation_auto_layout as solver
from presentation_preflight import preflight_document
import presentation_stack_reflow as reflow
import presentation_ui_blocks as ui
import presentation_ui_diagrams as diagrams
from report_ppt import DEFAULT_TEMPLATE, load_template


def _group(doc):
    return doc["pages"][0]["blocks"][1]


def _pair(kind="org_chart", chart="ordered-column", *, floor=.48, reverse=False, footer=False,
          diagram_is_focal=False):
    doc = _doc(floor=floor, footer=footer)
    role = "focal" if diagram_is_focal else "context"
    diagram = dict(deepcopy(ui.UI_BLOCKS[kind]["example"]), focus_role=role)
    sample = SOURCE / "how-to-report/assets/design-system/chart-assets/examples" / f"{chart}.json"
    series = dict(json.loads(sample.read_text("utf-8-sig")), id="series", block="ft_chart",
                  focus_role="context" if diagram_is_focal else "focal")
    _group(doc)["items"] = [series, diagram] if reverse else [diagram, series]
    return doc


def _wide_matrix():
    # The legend can wrap, but a six-column matrix still needs room for
    # the complete department name in the final header.
    doc = _pair("raci_matrix", "equalised-cartogram", diagram_is_focal=True, floor=.5)
    matrix = _group(doc)["items"][0]
    matrix["roles"].extend(["内审", "供应链管理组"])
    for row in matrix["tasks"]:
        row["assignments"].extend(["I", "C"])
    return doc


def _staged(spec, colors, where):
    """Isolate the first-render overflow from any production fork style."""
    width = spec["canvas_width"]
    if width < 800:
        raise ui.TemplateInputError("canvas_width must be larger")
    height = spec.get("_joint_height", 470)
    text = "".join(f'<text x="{x}" y="{y}" font-family="Microsoft YaHei" font-size="20">{s}</text>'
                   for x, y, s in ((15, 30, "输入"), (320, 65, "甲"), (320, 137, "乙")))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">{text}</svg>', width, height)


def _extra(plan):
    return [t for t in plan["trials"] if "height_refinement" in t]


class StackReflowTests(unittest.TestCase):
    def reject(self, doc):
        before = deepcopy(doc)
        with self.assertRaises(solver.AutoLayoutError) as caught:
            solver.solve_auto_layout(doc)
        self.assertEqual(doc, before)
        plan = caught.exception.report["pages"][0]
        self.assertIsNone(plan["choice"])
        return plan

    def test_measured_retries_preserve_slots_copy_role_order_and_replay(self):
        for doc in (_pair(), _pair("mind_map", "streamgraph", reverse=True, floor=.49), _wide_matrix()):
            with self.subTest(kind=_group(doc)["items"][0]["block"]):
                original = deepcopy(doc)
                author, report = solver.solve_auto_layout(doc)
                self.assertEqual(doc, original)
                group = _group(author)
                self.assertEqual(group["items"], _group(doc)["items"])
                self.assertEqual(group["block"], "stack")
                self.assertNotIn("_joint_height", json.dumps(author))
                plan = report["pages"][0]
                row, = _extra(plan)
                info = row["height_refinement"]
                self.assertEqual(info["basis"], "measured")
                self.assertTrue(row["valid"])
                origin, = info["from_indices"]
                before = plan["trials"][origin]
                self.assertEqual(before["code"], "focal_hierarchy_breach")
                m, new = before["metrics"], plan["metrics"]
                f = info["min_focal_share"]
                height = sum(s[3] for s in m["slots"].values()) + m["stack_height"]["bottom"]["slack_px"]
                self.assertAlmostEqual(height, info["total_height_px"], places=5)
                root = info["item_id"]
                shell = m["slots"][root][3] - m["inner_space"][root]["wrapper_xywh"][3]
                target = (math.floor((1-f) * height - shell) if info["diagram_role"] == "context"
                          else math.ceil(f * height - shell))
                self.assertEqual(info["target_height_px"], target)
                self.assertGreaterEqual(new["focal_share"], f)
                self.assertFalse(new["missing_fields"] or new["conflicts"] or new["ellipsis"])
                self.assertGreaterEqual(new["font_min_pt"] + .001, m["font_min_pt"])
                self.assertLessEqual(new["page_space"]["whitespace_ratio"], m["page_space"]["whitespace_ratio"])
                for key, box in new["slots"].items():
                    self.assertEqual(box[2], m["slots"][key][2])
                restored = json.loads(json.dumps(author, allow_nan=False))
                def measure(svg, scene, **_):
                    chart, = [e for e in scene["elements"] if e["type"] == "chart"]
                    metadata = chart["metadata"]
                    self.assertIs(type(metadata["joint_height_px"]), int)
                    self.assertEqual(metadata["joint_height_px"], target)
                    self.assertEqual(metadata["ui_block_id"], "ft_chart")
                    self.assertEqual(metadata["ui_block_instance_id"], "series")
                    self.assertEqual(chart["frame"], new["inner_space"]["series"]["child_xywh"])
                    return hashlib.sha256(svg.encode()).hexdigest()

                for collect in (False, True):
                    report = preflight_document(restored, collect_all_errors=collect, page_observer=measure)
                    self.assertTrue(report["valid"])
                    self.assertEqual(report["pages"][0]["measurement"], new["svg_sha256"])

    def test_binding_for_resolved_facts_and_changed_budget_or_content_is_rejected(self):
        doc = _pair()
        diagram = _group(doc)["items"][0]
        doc["facts"]["label"] = {"value": diagram["root"]["title"]}
        diagram["root"]["title"] = "{{fact:label}}"
        doc["brief"]["fact_binding_policy"] = "strict"
        author, _ = solver.solve_auto_layout(doc)
        self.assertEqual(_group(author)["items"], _group(doc)["items"])
        self.assertTrue(preflight_document(author)["valid"])
        for edit in ("changed_budget", "stale_fact", "injected_internal"):
            bad = deepcopy(author)
            if edit == "changed_budget":
                _group(bad)["joint_reflow"]["budget"]["total_height_px"] += 10
            elif edit == "stale_fact":
                bad["facts"]["label"]["value"] = "新事实"
            else:
                _group(bad)["items"][0]["_joint_height"] = 256
            measured = preflight_document(bad, collect_all_errors=True)
            self.assertFalse(measured["valid"], edit)
            self.assertRegex(measured["pages"][0]["error"], "joint_reflow|internal stack")

    def test_replay_cannot_apply_a_measured_budget_to_a_changed_page_or_profile(self):
        intent = _pair()
        intent["facts"]["caption"] = {"value": "排程"}
        intent["pages"][0]["blocks"][0]["title"] = "{{fact:caption}}"
        author, report = solver.solve_auto_layout(intent)
        marker = _group(author)["joint_reflow"]
        self.assertEqual(marker["tokens_sha256"], report["tokens_sha256"])
        for edit in ("header", "footer", "padding", "gap", "nested", "type", "tokens"):
            with self.subTest(edit=edit):
                bad = deepcopy(author)
                page = bad["pages"][0]
                if edit == "header":
                    bad["facts"]["caption"]["value"] = "跨区域进度与交付周期" * 4
                elif edit == "footer":
                    page["blocks"].append(dict(id="foot", block="source_footer", text="来源：阶段记录"))
                elif edit == "padding":
                    page["padding"] = [120, 70, 120, 73]
                elif edit == "gap":
                    page["gap"] = 60
                elif edit == "nested":
                    page["blocks"][1] = dict(block="stack", id="outer", items=[
                        _group(bad), dict(id="post", block="callout_banner", label="说明", text="校验")])
                elif edit == "type":
                    _group(bad)["type"] = "split"
                else:
                    _group(bad)["joint_reflow"]["tokens_sha256"] = "0" * 64
                with self.assertRaisesRegex(ui.TemplateInputError, "joint_reflow|internal stack"):
                    preflight_document(bad)
                measured = preflight_document(bad, collect_all_errors=True)
                self.assertFalse(measured["valid"])
        # The changed tokens are external to the authored JSON.
        values = load_template(DEFAULT_TEMPLATE, None)[2]
        values["theme_pack"] = {"chrome": {"safe_padding": [120, 70, 120, 73]}}
        with self.assertRaisesRegex(ui.TemplateInputError, "stale joint_reflow"):
            ui.expand_ui_blocks_in_document(author, tokens=values)

    def test_replay_is_portable_across_independent_pages_and_non_layout_edits(self):
        author, report = solver.solve_auto_layout(_pair())
        original = report["pages"][0]["metrics"]["svg_sha256"]
        author.update(project_id="portable", revision=2)
        author["pages"][0]["notes"] = "演讲备注不影响排版"
        author["pages"].insert(0, dict(id="other", kind="layout", intent="analysis", blocks=[
            dict(id="intro", block="slide_header", title="试排", takeaway="独立测量")]))
        for collect in (False, True):
            result = preflight_document(author, collect_all_errors=collect,
                                        page_observer=lambda svg, **_: hashlib.sha256(svg.encode()).hexdigest())
            self.assertTrue(result["valid"])
            self.assertEqual(result["pages"][1]["measurement"], original)

    def test_oversized_starts_with_estimate_then_only_a_measured_share_can_retry(self):
        doc = _pair("fork_paths", "sunburst", floor=.5)
        _group(doc)["items"][0] = dict(id="branch", block="fork_paths", focus_role="context",
                                       source=dict(label="输入"), paths=[dict(title="甲"), dict(title="乙")])
        with patch.dict(diagrams.GENERATORS, {"fork_paths": _staged}):
            author, report = solver.solve_auto_layout(doc)
            plan = report["pages"][0]
            first, second = _extra(plan)
            self.assertEqual(first["height_refinement"]["basis"], "slot_estimate")
            self.assertEqual(first["code"], "focal_hierarchy_breach")
            self.assertEqual(second["height_refinement"]["basis"], "measured")
            self.assertEqual(second["height_refinement"]["from_indices"], [first["index"]])
            self.assertGreater(first["height_refinement"]["target_height_px"],
                               second["height_refinement"]["target_height_px"])
            self.assertTrue(second["valid"])
            again, warm = solver.solve_auto_layout(doc, prior=report)
            self.assertEqual(again, author)
            self.assertEqual(_extra(warm["pages"][0]), [first, second])
            self.assertTrue(preflight_document(author)["valid"])

    def test_no_unmeasured_estimate_without_split_capacity_evidence(self):
        doc = _pair("house_pillars")
        group = _group(doc)
        scope = reflow.replay_scope(doc["pages"][0], 1, "a" * 64)
        variants = list(solver._alternatives(group, group))
        trials: list[dict] = [dict(index=i, candidate=choice, code="field_too_long")
                              for i, (choice, *_) in enumerate(variants)]
        stack, = [r for r in trials if r["candidate"]["topology"] == "stack"]
        stack.update(code="slot_capacity", reason="layout: container cannot contain its children")
        _, proof = next(reflow.stack_refinements(variants, {"trials": trials}, group, scope))
        self.assertEqual(proof["basis"], "slot_estimate")
        for rows in ([stack], trials):
            if len(rows) > 1:
                next(t for t in rows if t is not stack)["additional_blockers"] = [dict(code="text_minimum")]
            self.assertEqual(list(reflow.stack_refinements(variants, {"trials": rows}, group, scope)), [])

    def test_no_retry_on_explicit_size_conflict_unverified_bottom_or_over_limit(self):
        pinned = _pair()
        _group(pinned)["items"][1]["min_height"] = 150
        extra = _pair()
        extra["pages"][0]["blocks"].append(dict(id="more", block="callout_banner", label="注意", text="测量校验"))
        over = _pair()
        over["pages"][0]["blocks"][0]["title"] = "超过页面文案限制" * 12
        for doc in (pinned, extra, over):
            self.assertFalse(_extra(self.reject(doc)))
        foot = self.reject(_pair(footer=True))
        row, = _extra(foot)
        self.assertFalse(row["valid"])
        idx, = row["height_refinement"]["from_indices"]
        edge = foot["trials"][idx]["metrics"]["stack_height"]["bottom"]
        self.assertEqual(edge["basis"], "pinned_footer")

    def test_internal_height_and_plan_not_accepted_from_intent(self):
        for field, value in (("_joint_height", 240), ("joint_reflow", {}), ("joint_height_px", 240),
                             ("metadata", {"joint_height_px": 240})):
            doc = _pair()
            child = _group(doc)["items"][0]
            child[field] = value
            with self.assertRaises(solver.AutoLayoutError) as caught:
                solver.solve_auto_layout(doc)
            self.assertEqual(caught.exception.report["code"], "invalid_contract")
            with self.assertRaises(ui.TemplateInputError):
                ui.lower_ui_block(child)
        malformed = dict(_group(_pair()), block="stack", joint_reflow={"budget": None})
        with self.assertRaises(ui.TemplateInputError):
            ui.lower_ui_block(malformed, slot_width=1180, slot_height=500)

    def test_chart_signal_is_absent_on_ordinary_stack_and_rejected_on_raw_input(self):
        doc = _pair()
        group = _group(doc)
        group["block"] = "stack"
        group.pop("relation")
        group.pop("quality_gates")
        expanded, _ = ui.expand_ui_blocks_in_document(doc)
        self.assertNotIn("joint_height_px", json.dumps(expanded))
        for scene in (False, True):
            chart = dict(type="chart", metadata={"joint_height_px": 240})
            page = dict(kind="scene", elements=[chart]) if scene else dict(
                kind="layout", layout=dict(id="series", type="leaf", element=chart))
            with self.assertRaisesRegex(ui.TemplateInputError, "internal stack"):
                ui.expand_ui_blocks_in_document({"pages": [page]})

    def test_copy_size_and_space_regressions_cannot_be_hidden_by_share(self):
        _, report = solver.solve_auto_layout(_pair())
        page = report["pages"][0]
        trial, = _extra(page)
        index, = trial["height_refinement"]["from_indices"]
        anchor = page["trials"][index]
        key = ("orgc", "标题")
        observed = {index: {key: [16., 12.]}, trial["index"]: {key: [12., 16.]}}
        self.assertIsNone(reflow.reflow_regression(trial, anchor, observed))
        for sizes, code in (([16.], "incomplete_copy"), ([15., 12.], "text_minimum")):
            marks = {**observed, trial["index"]: {key: sizes}}
            issue = reflow.reflow_regression(trial, anchor, marks)
            self.assertEqual((issue or [None])[0], code)
        old = anchor["metrics"]
        new = deepcopy(old)
        new["page_space"]["max_empty_rect"][3] += .00001
        self.assertIsNone(reflow._compare_space(old, new, {}))
        new["page_space"]["max_empty_rect"][3] += 3
        self.assertTrue(reflow._compare_space(old, new, {}))
        new = deepcopy(old)
        for name in ("geom3", "trained3", "trained10"):
            new["visual_space"][name]["occupied_cells"] -= 1
        self.assertTrue(reflow._compare_space(old, new, {}))
        new["visual_space"]["model"] = "other"
        self.assertIsNone(reflow._compare_space(old, new, {}))


if __name__ == "__main__":
    unittest.main()
