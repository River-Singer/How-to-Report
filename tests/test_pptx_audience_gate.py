"""Final slide order, visible-copy and occlusion regression tests. No Office or models."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile

SRC = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SRC / k / "scripts") for k in ("how-to-report", "shared")]

import audit_checklist as audit
from pptx_facts import inspect_pptx_facts
from pptx_copy_rules import source_footer_ids, verbatim_reason
from pptx_visibility import A, P
import ppt_runtime
import presentation_compiler as compiler
from presentation_audience_svg import count_rendered_svg_chars, svg_observations
from presentation_copy_budget import copy_budget, count_pptx_slide_texts, page_copy
from presentation_doctor import run_doctor
from presentation_library import profile_identity
from presentation_preflight import preflight_document
from presentation_ui_blocks import UI_BLOCKS

R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PNS = f'xmlns:p="{P[1:-1]}" xmlns:a="{A[1:-1]}" xmlns:r="{R}"'
WHITE = '<a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill>'
X, Y, W, H = 1_020_000, 340_000, 1_620_000, 740_000


def shape(key, text="", *, box=(X, Y, W, H), fill="<a:noFill/>", geom="rect", hidden=False, rot=0):
    x, y, w, h = box
    run = (f'<p:txBody><a:bodyPr wrap="none"/><a:p><a:r><a:rPr sz="1800"/>'
           f'<a:t>{escape(text)}</a:t></a:r></a:p></p:txBody>') if text else ""
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{key}" name="object" hidden="{int(hidden)}"/>'
            f'<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm rot="{rot}">'
            f'<a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
            f'<a:prstGeom prst="{geom}"><a:avLst/></a:prstGeom>{fill}</p:spPr>{run}</p:sp>')


def group(body, *, hidden=False):
    # Child unit transforms are x -> 3_040_000 - 2x, y -> 140_000 + y/2.
    return (f'<p:grpSp><p:nvGrpSpPr><p:cNvPr id="91" name="group" hidden="{int(hidden)}"/>'
            '<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm flipH="1">'
            f'<a:off x="{X}" y="{Y}"/><a:ext cx="{W}" cy="{H}"/>'
            f'<a:chOff x="200000" y="400000"/><a:chExt cx="{W // 2}" cy="{H * 2}"/>'
            f'</a:xfrm></p:grpSpPr>{body}</p:grpSp>')


def slide(children, *, show=True):
    return f'<p:sld {PNS} show="{int(show)}"><p:cSld><p:spTree>{children}</p:spTree></p:cSld></p:sld>'


def package(path, slides: dict[int, str], *, order=None):
    refs = "".join(f'<p:sldId id="{300 + index}" r:id="r{number}"/>'
                   for index, number in enumerate(order if order is not None else slides))
    rels = "".join(f'<Relationship Id="r{n}" Type="{R}/slide" Target="slides/slide{n}.xml"/>' for n in slides)
    with ZipFile(path, "w") as zf:
        zf.writestr("ppt/presentation.xml", f'<p:presentation {PNS}><p:sldIdLst>{refs}</p:sldIdLst>'
                    '<p:sldSz cx="12000000" cy="7000000"/></p:presentation>')
        zf.writestr("ppt/_rels/presentation.xml.rels",
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    f'{rels}</Relationships>')
        for key, xml in slides.items():
            zf.writestr(f"ppt/slides/slide{key}.xml", xml)
    return path


class FrameFactsTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pptx = Path(tmp.name) / "slide.pptx"

    def observe(self, children):
        package(self.pptx, {8: slide(children)})
        return inspect_pptx_facts(self.pptx)["pages"][0]

    def test_cover_layer_order_and_inherited_hide_are_independent_of_name(self):
        label = shape(31, "标签")
        front = shape(77, fill=WHITE)
        self.assertEqual(self.observe(front + label)["occlusions"], [])
        hit = self.observe(label + front)
        self.assertEqual(hit["rendered_pptx_chars"], 2)
        self.assertEqual(hit["occlusions"][0]["target"]["native_id"], "31")
        self.assertEqual(hit["occlusions"][0]["masks"][0]["native_id"], "77")
        hidden = self.observe(group(label, hidden=True) + front)
        self.assertEqual(hidden["occlusions"], [])
        self.assertEqual(hidden["rendered_pptx_chars"], 0)
        self.assertEqual(hidden["hidden"][-1]["hidden_by"], ["91"])
        self.assertEqual(self.observe(label + shape(77, fill=WHITE, hidden=True))["occlusions"], [])
        self.assertEqual(self.observe(shape(32) + front)["occlusions"], [])

    def test_exact_coverage_union_through_scaled_reversed_group_and_one_emu_gap(self):
        label = shape(31, "标签")
        right = shape(14, fill=WHITE, box=(200000, 400000, W // 4, H * 2))
        left = shape(15, fill=WHITE, box=(200000 + W // 4, 400000, W // 4, H * 2))
        full = self.observe(label + group(left + right))["occlusions"]
        self.assertEqual(len(full), 1)
        self.assertEqual({m["native_id"] for m in full[0]["masks"]}, {"14", "15"})
        self.assertTrue(all(m["parents"] == ["91"] for m in full[0]["masks"]))
        gap_left = shape(15, fill=WHITE, box=(200001 + W // 4, 400000, W // 4, H * 2))
        gap = self.observe(label + group(gap_left + right))
        self.assertFalse(gap["occlusions"])
        self.assertIn("partial_frame_overlap", gap["unresolved"][0]["reasons"])
        self.assertFalse(self.observe(label + group(left + right, hidden=True))["occlusions"])
        slit = (shape(82, fill=WHITE, box=(X, Y, W // 2, H))
                + shape(83, fill=WHITE, box=(X + W // 2 + 1, Y, W // 2, H)))
        self.assertFalse(self.observe(label + slit)["occlusions"])

    def test_no_opaque_claim_on_transparency_crop_rotation_nonrectangles_or_unknown_ink(self):
        label = shape(31, "标签")
        for front in (shape(4), shape(4, fill=WHITE, geom="ellipse"), shape(4, fill=WHITE, rot=5),
                      shape(4, fill=WHITE.replace('/>', '><a:alpha val="99999"/></a:srgbClr>')),
                      shape(4, fill='<a:solidFill><a:schemeClr val="bg1"/></a:solidFill>'),
                      shape(4, fill=WHITE).replace("p:sp>", "p:pic>").replace("p:nvSpPr>", "p:nvPicPr>")):
            with self.subTest(front=front):
                self.assertFalse(self.observe(label + front)["occlusions"])
        for target in (shape(31, "超出框的长标签" * 10), shape(31, "标签", rot=60), label.replace('sz="1800"', "")):
            result = self.observe(target + shape(4, fill=WHITE))
            self.assertEqual(result["occlusions"], [])
            self.assertTrue(result["unresolved"])

    def test_hidden_drawing_styles_are_not_visible_audience_violations(self):
        tiny = shape(31, "微字", fill="<a:gradFill/>").replace('sz="1800"', 'sz="500"')
        package(self.pptx, {9: slide(group(tiny, hidden=True)), 6: slide(tiny, show=False),
                            4: slide(tiny.replace('hidden="0"', 'hidden="1"')), 3: slide(tiny)})
        doctor = run_doctor(pptx_path=self.pptx, run_preflight=False)
        blockers = [(f["page_id"], f["code"]) for f in doctor["blockers"]]
        self.assertCountEqual(blockers, [("slide-04", "DOC_MICRO_FONT_LT_9PT"),
                                         ("slide-04", "DOC_BODY_GRADIENT_FORBIDDEN")])

    def test_uncertain_paint_and_duplicate_numeric_ids_do_not_prove_occlusion(self):
        label = shape(31, "标签")
        mask = shape(4, fill=WHITE)
        invisible = label.replace('sz="1800"/>', 'sz="1800"><a:solidFill><a:srgbClr val="334455">'
                                                  '<a:alpha val="0"/></a:srgbClr></a:solidFill></a:rPr>')
        clipped = label.replace('wrap="none"', 'horzOverflow="clip" vertOverflow="clip"')
        for children in (invisible + mask,
                         clipped.replace('sz="1800"/>', 'sz="1800"><a:noFill/></a:rPr>') + mask,
                         label + mask.replace('id="4"', 'id="031"'),
                         label + mask.replace('rot="0"', 'flipV="unknown"')):
            with self.subTest(children=children):
                observed = self.observe(children)
                self.assertFalse(observed["occlusions"])
                self.assertTrue(observed["unresolved"])
                self.assertEqual(observed["rendered_pptx_chars"], 2)

    def test_real_slide_order_hidden_slides_orphans_and_copy_boundary(self):
        raw = {n: slide(shape(6, "字" * k), show=n != 13) for n, k in
               [(2, 201), (49, 200), (17, 260), (5, 261), (99, 420), (13, 310)]}
        package(self.pptx, raw, order=[49, 2, 17, 5, 13])
        result = inspect_pptx_facts(self.pptx)
        self.assertEqual(result["orphan_slide_parts"], ["ppt/slides/slide99.xml"])
        self.assertEqual([p["rendered_pptx_chars"] for p in result["pages"]], [200, 201, 260, 261, 310])
        self.assertEqual([p["copy_level"] for p in result["pages"]], ["ok", "dense", "dense", "over", "over"])
        self.assertEqual([b["page_index"] for b in result["blockers"]], [2, 3, 4])
        self.assertEqual([s["page_id"] for s in count_pptx_slide_texts(self.pptx, list("ABCDE"))], list("ABCDE"))
        self.assertEqual(count_pptx_slide_texts(self.pptx)[0]["slide_part"], "ppt/slides/slide49.xml")
        doctor = run_doctor(pptx_path=self.pptx, run_preflight=False)
        self.assertEqual([b["page_id"] for b in doctor["blockers"] if b["code"] == "DOC_COPY_OVER_LIMIT"],
                         ["slide-02", "slide-03", "slide-04"])
        for wrong in ([2, 2], [999], []):
            package(self.pptx, raw, order=wrong)
            with self.assertRaises(ValueError):
                inspect_pptx_facts(self.pptx)
            result = run_doctor(pptx_path=self.pptx, run_preflight=False)
            self.assertIn("DOC_PPTX_FACTS_UNREADABLE", [b["code"] for b in result["blockers"]])

    def test_svg_counter_and_preflight_agree_on_source_body_and_footer(self):
        svg = ET.fromstring('<svg viewBox="0 0 1600 900"><text y="100">来源：' + '文' * 198
                            + '</text><text y="850">来源：表</text></svg>')
        self.assertEqual(count_rendered_svg_chars(svg), 201)
        observed = svg_observations(svg, {"id": "body"})
        self.assertEqual(observed["rendered_svg_chars"], 201)
        self.assertEqual([item["category"] for item in observed["blockers"]], ["copy_over_200"])

    def test_source_prefix_cannot_hide_body_table_or_slide_field(self):
        body = shape(19, "来源：" + "正" * 201)
        bottom = shape(20, "来源：资料表", box=(X, 6100000, W, H))
        table = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="45" name="表"/></p:nvGraphicFramePr>'
                 '<a:graphic><a:graphicData><a:tbl><a:tr><a:tc><a:txBody><a:p>'
                 '<a:r><a:t>来源：表</a:t></a:r><a:fld type="slidenum"><a:t>12</a:t></a:fld>'
                 '<a:fld type="custom"><a:t>列</a:t></a:fld></a:p></a:txBody></a:tc></a:tr></a:tbl>'
                 '</a:graphicData></a:graphic></p:graphicFrame>')
        chart = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="46" name="图"/></p:nvGraphicFramePr>'
                 '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"/>'
                 '</a:graphic></p:graphicFrame>')
        result = self.observe(body + bottom + table + chart)
        self.assertEqual(result["rendered_pptx_chars"], 209)
        self.assertTrue(result["exceeds_user_200_limit"])
        self.assertIn("native_chart_labels", result["unsupported"])
        self.assertEqual(result["excluded_copy"], [{"native_id": "20", "reason": "bottom_source_candidate", "chars": 6}])

    def test_english_words_are_measured_instead_of_treating_long_latin_words_as_chinese(self):
        for n, level in ((95, "ok"), (96, "dense"), (125, "dense"), (126, "over")):
            row = self.observe(shape(7, "audit " * n))
            self.assertEqual(row["language_profile"], "en")
            self.assertEqual(row["copy_level"], level)
            self.assertFalse(row["exceeds_user_200_limit"])
        doc = run_doctor(pptx_path=self.pptx, run_preflight=False)
        self.assertIn("DOC_COPY_OVER_LIMIT", [f["code"] for f in doc["warnings"]])
        self.assertNotIn("DOC_COPY_OVER_LIMIT", [f["code"] for f in doc["blockers"]])

    def test_external_connection_expectations_must_name_real_public_parts(self):
        self.observe(shape(31, "标签"))
        for expected in ({}, {"ppt/slides/slide77.xml": [{"name": "link"}]}, {"ppt/slides/slide8.xml": []}):
            with self.assertRaisesRegex(ValueError, "Connection requirements"):
                inspect_pptx_facts(self.pptx, expected=expected)


def plain(pid: str, length: int) -> dict:
    return {"id": pid, "kind": "layout", "layout_version": "0.1", "layout": {
        "type": "column", "id": pid + "-col", "children": [
            {"id": pid + "-copy", "type": "leaf", "element": {"type": "text", "role": "body", "text": "字" * length}},
        ]}}


def overlay() -> dict:
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 350">'
           '<text x="450" y="180" font-size="48" text-anchor="middle" fill="#17395B">核验</text>'
           '<rect x="0" y="0" width="900" height="350" fill="#FFFFFF"/></svg>')
    return {"id": "frame", "kind": "layout", "blocks": [{"id": "figure", "block": "custom_svg", "svg": svg}]}


def author(*pages) -> dict:
    return {"schema_version": "0.1", "project_id": "gate-regression", "revision": 1,
            "brief": {"audience": "评审组", "palette_id": "classic", "design_profile": profile_identity()},
            "sources": [], "facts": {}, "pages": list(pages)}


class AudienceBuildTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.built = Path(tmp.name) / "built"
        self.pptx = Path(tmp.name) / "deck.pptx"
        self.binding = Path(str(self.pptx) + ".final-binding.json")

    def export(self, doc, *, strict=False):
        compiler.build_project(doc, self.built, geometry_policy="computed", for_audience=strict,
                               allow_text_wall=True, defer_svg_gate=True)
        ppt_runtime.check_project(self.built)
        # The checked build remembers its audience purpose even on a subsequent export.
        return ppt_runtime.export_project(self.built, self.pptx, self.built / "tokens.json")

    def test_measured_copy_order_and_final_gate_reject_all_errors_before_publishing(self):
        doc = author(plain("ok", 200), overlay(), plain("excess", 201))
        preflight = preflight_document(doc, page_ids=["frame", "excess"])
        self.assertTrue(preflight["valid"], preflight.get("errors"))
        observations = [p["audience_observations"] for p in preflight["pages"]]
        self.assertEqual([p["stage"] for p in observations], ["rendered_svg"] * 2)
        self.assertEqual([b["category"] for p in observations for b in p["blockers"]],
                         ["text_frame_occluded", "copy_over_200"])
        with self.assertRaisesRegex(ValueError, "Rendered SVG audience gate"):
            compiler.build_project(doc, self.built, geometry_policy="computed", for_audience=True, allow_text_wall=True)
        self.assertFalse(self.built.exists())
        with self.assertRaises(ppt_runtime.PptRuntimeError) as failure:
            self.export(doc, strict=True)
        self.assertIn("copy_over_200", str(failure.exception))
        self.assertIn("text_frame_occluded", str(failure.exception))
        self.assertFalse(self.pptx.exists())
        self.assertFalse(self.binding.exists())
        self.assertFalse((self.built / "validation/ppt-export.json").exists())
        self.pptx.write_bytes(b"existing")
        with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "already exists"):
            ppt_runtime.export_project(self.built, self.pptx, self.built / "tokens.json")
        self.assertEqual(self.pptx.read_bytes(), b"existing")

    def test_incomplete_checked_audience_build_cannot_downgrade_to_technical_export(self):
        compiler.build_project(author(plain("over", 201)), self.built, geometry_policy="computed",
                               for_audience=True, allow_text_wall=True, defer_svg_gate=True)
        for missing in ("inputs/presentation.project.json", "engine-receipt.json"):
            with self.subTest(missing=missing):
                path = self.built / missing
                saved = path.read_bytes()
                path.unlink()
                ppt_runtime.check_project(self.built)
                with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "needs both engine receipt and compiled author"):
                    ppt_runtime.export_project(self.built, self.pptx, self.built / "tokens.json")
                self.assertFalse(self.pptx.exists())
                self.assertFalse(self.binding.exists())
                path.write_bytes(saved)
        receipt = self.built / "engine-receipt.json"
        edited = json.loads(receipt.read_text(encoding="utf-8"))
        edited["enforce_audience"] = "false"
        receipt.write_text(json.dumps(edited), encoding="utf-8")
        ppt_runtime.check_project(self.built)
        with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "Invalid audience policy"):
            ppt_runtime.export_project(self.built, self.pptx, self.built / "tokens.json")
        self.assertFalse(self.pptx.exists())
        self.assertFalse(self.binding.exists())

    def test_audience_waiver_and_gate_deferral_require_boolean_flags(self):
        for options in ({"allow_text_wall": "false"}, {"defer_svg_gate": 1}):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, "must be booleans"):
                compiler.build_project(author(plain("over", 201)), self.built, geometry_policy="computed",
                                       for_audience=True, **options)
        self.assertFalse(self.built.exists())

    def test_only_reachable_ui_blocks_can_exempt_copy(self):
        page = plain("body", 201)
        page.update(block="form_template", items=[{"block": "form_template"},
                                                {"block": "source_footer", "id": "body-copy"}])
        self.assertIsNone(verbatim_reason(page))
        self.assertEqual(source_footer_ids(page), set())
        self.assertFalse(page_copy(page)["verbatim_artifact"])
        with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "copy_over_200"):
            self.export(author(page), strict=True)
        self.assertFalse(self.pptx.exists())
        self.assertFalse(self.binding.exists())
        nested = {"layout": {"type": "row", "children": [{"type": "stack", "items": [
            {"block": "ui.form_template"}, {"block": "ui.source_footer", "id": "credit"}]}]}}
        self.assertEqual(verbatim_reason(nested), "ui.form_template")
        self.assertEqual(source_footer_ids(nested), {"credit"})

    def test_form_scope_is_limited_to_form_body_even_in_nested_layouts(self):
        form = {"id": "form", "block": "ui.form_template"}
        footer = {"id": "credit", "block": "source_footer"}
        header = {"id": "topic", "block": "ui.slide_header"}
        pure = {"type": "stack", "items": [form, footer]}
        self.assertEqual(verbatim_reason({"blocks": [header, pure]}), "ui.form_template")
        self.assertIsNone(verbatim_reason({"blocks": [header, footer]}))
        for other in ({"block": "ui.ft_chart"}, {"block": "callout_banner"},
                      {"type": "leaf", "element": {"type": "text", "text": "普通正文"}},
                      {"type": "leaf", "block": "form_template", "element": {"type": "chart"}}):
            with self.subTest(other=other):
                layout = {"type": "overlay", "children": [
                    header, {"block": "split", "items": [other, pure]}]}
                page = {"layout": layout}
                self.assertIsNone(verbatim_reason(page))
                self.assertEqual(source_footer_ids(page), {"credit"})
                self.assertIsNone(verbatim_reason(dict(page, verbatim_artifact="true")))
                self.assertEqual(verbatim_reason(dict(page, verbatim_artifact=True)), "verbatim_artifact")

    def test_form_with_chart_cannot_waive_the_whole_page_at_any_stage(self):
        from presentation_auto_layout import AutoLayoutError, solve_auto_layout
        chart = json.loads((SRC / "how-to-report/assets/design-system/chart-assets/examples/slope.json")
                           .read_text(encoding="utf-8"))
        form = UI_BLOCKS["form_template"]["example"]
        if not isinstance(form, dict):
            self.fail("Expected a form-template block example")
        group = {"id": "pair", "block": "auto_layout", "relation": "claim_evidence", "items": [
            dict(chart, id="chart", block="ft_chart", focus_role="context"),
            dict(form, id="form", focus_role="focal")]}
        page = {"id": "mixed", "kind": "layout", "intent": "analysis", "blocks": [
            {"id": "header", "block": "slide_header", "title": "组合试验", "takeaway": "仅检查部件容量和可见性"},
            group]}
        with self.assertRaises(AutoLayoutError) as failure:
            solve_auto_layout(author(page))
        plan, = failure.exception.report["pages"]
        self.assertIsNone(plan["copy_floor"]["verbatim_reason"])
        self.assertGreater(plan["copy_floor"]["minimum_excess"], 0)
        self.assertIn("copy_budget", [t.get("code") for t in plan["trials"]])
        self.assertEqual(plan["diagnosis"]["first_step"]["code"], "required_copy_over_limit")
        group.update(block="stack")
        group.pop("relation")
        doc = author(page)
        self.assertFalse(page_copy(page)["verbatim_artifact"])
        preview, = preflight_document(doc)["pages"]
        expected = preview["audience_observations"]
        self.assertIsNone(expected["verbatim_reason"])
        self.assertEqual([e["category"] for e in expected["blockers"]], ["copy_over_200"])
        with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "copy_over_200"):
            self.export(doc, strict=True)
        self.assertFalse(self.pptx.exists())
        self.assertFalse(self.binding.exists())
        self.built = self.built.with_name("technical")
        facts = self.export(doc)["audience_observations"]
        measured, = facts["pages"]
        self.assertIsNone(measured["verbatim_reason"])
        self.assertGreater(measured["rendered_pptx_chars"], 200)
        self.assertEqual(measured["rendered_pptx_chars"], expected["rendered_svg_chars"])
        self.assertEqual(copy_budget(doc, pptx_path=self.pptx)["exceeds_user_200_pages"], ["mixed"])
        doctor = run_doctor(pptx_path=self.pptx, run_preflight=False)
        self.assertIn("DOC_COPY_OVER_LIMIT", [r["code"] for r in doctor["blockers"]])
        review = audit.build_audit_checklist(self.built, pptx_path=self.pptx)
        self.assertEqual([row["category"] for row in review["audience_observations"]["blockers"]],
                         ["copy_over_200"])
        old = json.loads(self.binding.read_text(encoding="utf-8"))
        old["copy_context"]["pages"][0]["verbatim_reason"] = "ui.form_template"
        old["copy_context_sha256"] = audit.canonical_sha256(old["copy_context"])
        self.assertEqual(inspect_pptx_facts(self.pptx, bindings=old, author=doc)["author_binding"],
                         "inconsistent_declaration")
        self.assertEqual(inspect_pptx_facts(self.pptx, bindings=old)["blockers"], facts["blockers"])

    def test_advisory_checks_use_the_same_bool_and_form_scope(self):
        from presentation_modality import allocate_modality
        from presentation_segmentation import plan_cognitive_segmentation
        form = {"block": "ui.form_template"}
        ordinary = {"block": "ui.callout_banner", "text": "字"*201, "verbatim": "yes"}
        for page, accepted in [
            ({"blocks": [form, ordinary]}, False),
            ({"blocks": [{"block": "stack", "items": [form, {"block": "source_footer"}]}]}, True),
            ({"blocks": [ordinary], "verbatim_artifact": "true"}, False),
            ({"blocks": [ordinary], "verbatim_artifact": True}, True),
        ]:
            with self.subTest(page=page):
                self.assertIs(allocate_modality(page)["verbatim_exempt"], accepted)
                self.assertIs(plan_cognitive_segmentation(page)["metrics"]["verbatim_exempt"], accepted)

    def test_truthy_non_boolean_cannot_hide_the_joint_copy_advisory(self):
        from presentation_auto_layout import AutoLayoutError, solve_auto_layout
        from test_auto_layout_copy_hint import _two_flows
        from test_auto_layout_solver import _document
        with self.assertRaises(AutoLayoutError) as failure:
            solve_auto_layout(_document(dict(_two_flows(), verbatim_artifact="true")))
        page, = failure.exception.report["pages"]
        self.assertIsNone(page["copy_floor"]["verbatim_reason"])
        self.assertTrue(page["diagnosis"]["copy_hint"]["advisory_only"])

    def test_upgrading_technical_build_rechecks_design_before_publication(self):
        page = plain("accent", 90)
        page["layout"]["children"][0]["element"]["style"] = {"color": "secondary"}
        compiler.build_project(author(page), self.built, geometry_policy="computed")
        ppt_runtime.check_project(self.built)
        with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "accent-color body text abuse"):
            ppt_runtime.export_project(self.built, self.pptx, self.built / "tokens.json", for_audience=True)
        self.assertFalse(self.pptx.exists())
        self.assertFalse(self.binding.exists())
        self.assertFalse((self.built / "validation/ppt-export.json").exists())

    def test_missing_explicit_pptx_cannot_silently_fall_back_to_author_or_svg(self):
        doc = author(plain("clean", 40))
        compiler.build_project(doc, self.built, geometry_policy="computed")
        source = self.built / "inputs/presentation.project.json"
        doctor = run_doctor(author_path=source, pptx_path=self.pptx, run_preflight=False)
        self.assertIn("DOC_PPTX_FACTS_UNREADABLE", [r["code"] for r in doctor["blockers"]])
        with self.assertRaisesRegex(ValueError, "Requested PPTX not found"):
            copy_budget(doc, pptx_path=self.pptx)
        with self.assertRaisesRegex(audit.AuditValidationError, "Requested PPTX not found"):
            audit.build_audit_checklist(self.built, pptx_path=self.pptx)
        self.assertEqual(audit.build_audit_checklist(self.built)["audience_observations"]["stage"], "rendered_svg")

    def test_bound_form_exemption_uses_source_and_final_slide_evidence_only(self):
        form = {"id": "form", "kind": "layout", "blocks": [
            {"id": "header", "block": "slide_header", "title": "表单"},
            UI_BLOCKS["form_template"]["example"],
            {"id": "support", "block": "source_footer", "text": "原材料出处", "right_text": "内部版"}]}
        ticket = dict(plain("ticket", 201), verbatim_artifact=True)
        doc = author(form, ticket, plain("ok", 200))
        inspection = self.export(doc, strict=True)
        facts = inspection["audience_observations"]
        self.assertEqual(facts["author_binding"], "bound")
        self.assertEqual(facts["blockers"], [])
        self.assertEqual([p["copy_level"] for p in facts["pages"]], ["verbatim_exempt", "verbatim_exempt", "ok"])
        self.assertGreater(facts["pages"][0]["rendered_pptx_chars"], 200)
        self.assertEqual(sum(row["chars"] for row in facts["pages"][0]["excluded_copy"]), 8)
        self.assertEqual(inspect_pptx_facts(self.pptx)["blockers"], [])
        old = json.loads(self.binding.read_text(encoding="utf-8"))
        old["copy_context"]["pages"][0].pop("form_scope")
        old["copy_context_sha256"] = audit.canonical_sha256(old["copy_context"])
        self.assertEqual(inspect_pptx_facts(self.pptx, bindings=old, author=doc)["blockers"], [])
        alone = inspect_pptx_facts(self.pptx, bindings=old)
        self.assertEqual([row["page_index"] for row in alone["blockers"]], [1])
        self.assertEqual(alone["pages"][0]["unverified_form_scope"], "matching_author_required")
        self.assertEqual(alone["pages"][1]["verbatim_reason"], "verbatim_artifact")
        self.assertEqual(alone["pages"][2], facts["pages"][2])
        budget = copy_budget(doc, pptx_path=self.pptx)
        self.assertEqual(budget["exceeds_user_200_pages"], [])
        self.assertFalse(page_copy(dict(ticket, verbatim_artifact="true"))["verbatim_artifact"])
        wrong = deepcopy(doc)
        wrong["pages"].reverse()
        mismatched = inspect_pptx_facts(self.pptx, author=wrong)
        self.assertEqual(mismatched["author_binding"], "different_author")
        self.assertEqual(len(mismatched["blockers"]), 2)
        stale = json.loads(self.binding.read_text(encoding="utf-8"))
        stale["copy_context"]["pages"][2]["verbatim_reason"] = "verbatim_artifact"
        self.assertEqual(inspect_pptx_facts(self.pptx, bindings=stale)["author_binding"], "changed_copy_context")
        altered = json.loads(self.binding.read_text(encoding="utf-8"))
        altered["final_roster"]["ppt/slides/slide1.xml"]["sha256"] = "f" * 64
        self.binding.write_text(json.dumps(altered), encoding="utf-8")
        bad_link = inspect_pptx_facts(self.pptx)
        self.assertEqual(bad_link["author_binding"], "unbound_page")
        self.assertEqual([row["page_index"] for row in bad_link["blockers"]], [1, 2])
        with self.assertRaisesRegex(ValueError, "binding is stale"):
            copy_budget(doc, pptx_path=self.pptx)
        current = run_doctor(pptx_path=self.pptx, run_preflight=False)
        self.assertIn("DOC_PPTX_BINDING_MISMATCH", [row["code"] for row in current["blockers"]])
        with self.assertRaisesRegex(audit.AuditValidationError, "Stale PPTX author evidence"):
            audit.build_audit_checklist(self.built, pptx_path=self.pptx)
        self.binding.unlink()
        unbound = inspect_pptx_facts(self.pptx, author=doc)
        self.assertEqual(unbound["author_binding"], "no_binding")
        self.assertEqual([row["page_index"] for row in unbound["blockers"]], [1, 2])

    def test_doctor_and_independent_audit_recount_after_checklist_observations_are_removed(self):
        doc = author(overlay(), plain("too-long", 201))
        raw = self.export(doc)
        findings = raw["audience_observations"]["blockers"]
        self.assertEqual([f["category"] for f in findings], ["text_frame_occluded", "copy_over_200"])
        current = run_doctor(pptx_path=self.pptx, run_preflight=False)
        self.assertEqual([item["actual"]["category"] for item in current["blockers"]
                          if item["code"] in {"DOC_COPY_OVER_LIMIT", "DOC_TEXT_FRAME_OCCLUDED"}],
                         [row["category"] for row in findings])
        checklist = audit.build_audit_checklist(self.built, pptx_path=self.pptx)
        self.assertEqual(checklist.pop("audience_observations")["blockers"], findings)
        checklist.pop("exceeds_user_200_pages", None)
        checklist.pop("rendered_over_200_pages", None)
        for p in checklist["pages"]:
            p.pop("copy_review", None)
        ids = [p["page_id"] for p in checklist["pages"]]
        checks = {k: {"status": "pass", "findings": []} for k, _ in audit.CORE_OBJECTIVES}
        if checklist.get("headline_review_pages"):
            checks["A3_narrative_voice"]["headline_reviews"] = [
                {
                    "page_id": pid,
                    "summarization_assessment": f"{pid} 负向门禁夹具标题概括能力核验",
                    "declarative_assessment": f"{pid} 负向门禁夹具陈述能力与听众可读性核验",
                    "verdict": "pass",
                    "suggested_rewrite": None,
                }
                for pid in checklist["headline_review_pages"]
            ]
        if checklist.get("visual_carrier_challenge_pages"):
            checks["A5_visual_craft"]["carrier_challenges"] = [
                {
                    "page_id": pid,
                    "cognitive_role": f"{pid} 受众正文校验",
                    "competing_alternatives": [{"modality": "chart", "candidate": f"alt_chart_{i}", "comparison": f"{pid} 对比图表与当前文本表达差异"}],
                    "enrichment_check": f"{pid} 核查微图形需求",
                    "verdict": "keep",
                    "rationale": f"{pid} 负向门禁夹具核验",
                }
                for i, pid in enumerate(checklist["visual_carrier_challenge_pages"])
            ]
        checks[audit.A8_ID] = {"status": "pass", "findings": [], "page_checks": [
            {"page_id": pid, "preserved": ["测试"], "simplified": [], "omitted": [], "critical_distortion": False}
            for pid in checklist["a8_triggered_pages"]]}
        # Negative fixture only. The verifier must reject an unsupported claim of approval.
        claim = {"schema": audit.RESULTS_SCHEMA, "checklist_sha256": audit.canonical_sha256(checklist),
                 "input_sha256": checklist["input_sha256"], "pptx_sha256": checklist["pptx_sha256"],
                 "project_id": doc["project_id"], "revision": doc["revision"], "pages_covered": ids,
                 "auditor": {"context": "isolated_clean", "blind_first_read": True, "viewed_png_pages": ids},
                 "objectives": checks, "additional_checks": [], "gate_status": "pass"}
        with self.assertRaisesRegex(audit.AuditValidationError, "overclaims"):
            audit.verify_audit_results(checklist, claim, build_dir=self.built, pptx_path=self.pptx)
        claim["gate_status"] = "blocked"
        reviewed = audit.verify_audit_results(checklist, claim, pptx_path=self.pptx)
        self.assertEqual(reviewed["objective_visual_blockers"], findings)
        self.assertFalse(reviewed["status_stages"]["delivery_approved"])
        edited = json.loads(self.binding.read_text(encoding="utf-8"))
        edited["copy_context"]["pages"][1]["verbatim_reason"] = "verbatim_artifact"
        edited["copy_context_sha256"] = audit.canonical_sha256(edited["copy_context"])
        self.binding.write_text(json.dumps(edited), encoding="utf-8")
        with self.assertRaisesRegex(audit.AuditValidationError, "Final binding differs"):
            audit.verify_audit_results(checklist, claim, pptx_path=self.pptx)
        self.binding.unlink()
        with self.assertRaisesRegex(audit.AuditValidationError, "Missing final binding"):
            audit.verify_audit_results(checklist, claim, build_dir=self.built, pptx_path=self.pptx)

    def test_amended_author_estimate_yields_to_rendered_content(self):
        doc = author(plain("fewer", 261))
        report = copy_budget(doc, layout_pages=[{"page_id": "fewer", "rendered_svg_chars": 192}])
        self.assertEqual(report["over_limit_pages"], [])
        self.assertEqual(report["pages"][0]["author_status"], "over")
        self.assertEqual(report["pages"][0]["status"], "ok")
        self.assertEqual(report["pages"][0]["effective_visible_chars"], 192)


if __name__ == "__main__":
    unittest.main()
