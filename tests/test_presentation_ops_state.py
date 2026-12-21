"""State insertion and reflow with generated native packages, no Office or user files."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
from typing import Any
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
from presentation_curve_geometry import EMU
from presentation_ops import execute_operation
from presentation_ops_common import SCHEMA
import presentation_ops_state as state
import presentation_ops_state_layout as layout
from test_presentation_ops_native import (
    A, CHART, LAYOUT, MASTER, RELS, SLIDE, WORKBOOK, fixture, operation, package, relationships,
    select, shape, tree, unpack,
)


class TestMetrics:
    """Portable deterministic shaping double. The real bundled text_measure still runs."""
    def shape(self, text, family, size, weight):
        w = sum(.55 if c.isascii() else 1. for c in text)*size
        return {"status": "measured", "glyph_count": len(text), "advance_px": w,
                "advance_without_kerning_px": w, "ink_bounds_relative_to_baseline": [0, -.8*size, w, size],
                "engine": "fixture", "fonts": [{"sha256": "a"*64, "face_index": 0, "weight": weight,
                                                "path": "do-not-persist"}]}


def transform(x, y, w, h, ns="a"):
    return (f'<{ns}:xfrm><a:off x="{x*EMU}" y="{y*EMU}"/><a:ext cx="{w*EMU}" cy="{h*EMU}"/>'
            f'</{ns}:xfrm>')


def block(number, x, y, w, h, *, title=""):
    fill = '<a:solidFill><a:srgbClr val="385574"/></a:solidFill>'
    body = ""
    if title:
        fill = '<a:noFill/>'
        body = ('<p:txBody><a:bodyPr wrap="none" anchor="ctr" lIns="0" rIns="0" tIns="0" bIns="0">'
                '<a:noAutofit/></a:bodyPr><a:lstStyle/><a:p><a:pPr algn="l"/><a:r><a:rPr sz="1800" b="1">'
                '<a:solidFill><a:srgbClr val="172F44"/></a:solidFill>'
                '<a:latin typeface="Microsoft YaHei"/><a:ea typeface="Microsoft YaHei"/></a:rPr>'
                f'<a:t>{title}</a:t></a:r></a:p></p:txBody>')
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{number}" name="同名"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr>{transform(x,y,w,h)}<a:prstGeom prst="rect"/>{fill}<a:ln><a:noFill/></a:ln>'
            f'<a:effectLst/></p:spPr>{body}</p:sp>')


def drawing(*, w=600, extra=""):
    parts = fixture()
    root = "ppt/presentation.xml"
    parts[root] = parts[root].replace(b"</p:presentation>", (
        f'<p:sldSz cx="{1440*EMU}" cy="{810*EMU}"/></p:presentation>').encode())
    parts[LAYOUT] = tree("", "sldLayout", 'type="blank"')
    parts[MASTER] = tree("", "sldMaster", extra='<p:clrMap bg1="lt1"/>').replace(
        b"<p:cSld>", b'<p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg>')
    parts["ppt/slideMasters/_rels/master.xml.rels"] = relationships(("t", "theme", "../theme/colors.xml"))
    parts["ppt/theme/colors.xml"] = (
        f'<a:theme xmlns:a="{A}"><a:themeElements><a:clrScheme><a:lt1><a:srgbClr val="FFFFFF"/>'
        '</a:lt1></a:clrScheme><a:fmtScheme><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/>'
        '</a:solidFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>').encode()
    chart_type = "http://schemas.openxmlformats.org/drawingml/2006/chart"
    chart = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="73" name="统计图"/>'
             '<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr>'
             f'<p:nvPr/></p:nvGraphicFramePr>{transform(745,205,610,420,"p")}'
             f'<a:graphic><a:graphicData uri="{chart_type}"><c:chart xmlns:c="{chart_type}" r:id="chart"/>'
             '</a:graphicData></a:graphic></p:graphicFrame>')
    parts[SLIDE] = tree("\r\n".join([block(41, 90, 110, w, 50, title="进度概览"),
                                   block(85, 720, 110, 2, 570), chart, extra,
                                   block(96, 80, 738, 1280, 2), "<p:extLst/>"]))
    parts[RELS] = relationships(("layout", "slideLayout", "../slideLayouts/layout.xml"),
                                ("chart", "chart", "../charts/chart.xml"))
    return parts


def version(head):
    return {"project_id": head["project_id"], "base_revision": head["current_revision"],
            "manifest_hash": head["manifest_hash"]}


def ref(row):
    return {"object_id": row["object_id"], "binding": row["binding"]}


class StateTests(unittest.TestCase):
    op: dict[str, Any]

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="managed-arrow-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        replacement = patch.object(layout, "_FontSession", TestMetrics)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.open(drawing())

    def send(self, action, **params):
        return execute_operation({"schema": SCHEMA, "action": action, "project": str(self.project), **params})

    def ok(self, action, **params):
        result = self.send(action, **params)
        self.assertEqual(result["status"], "OK", result)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        return result

    def open(self, parts):
        self.project = self.root / f"v{len(list(self.root.iterdir()))}.htrops"
        source = self.project.with_suffix(".pptx")
        self.blob = package(parts)
        source.write_bytes(self.blob)
        self.head = self.ok("native-import", input=str(source))
        self.rows = self.ok("object.list", page=2)
        role_ids = {"heading": 41, "data": 73, "footer": 96, "divider": 85}
        self.op = {"op": "state_pair.insert", "page_id": self.head["pages"][1]["page_id"],
                   "slot": {k: ref(select(self.rows, i)) for k, i in role_ids.items()},
                   "labels": ["处理中", "完成"]}
        self.protect = [{"object_id": select(self.rows, 73)["object_id"], "include_dependencies": True},
                        {"page_id": self.head["pages"][0]["page_id"]}]

    def params(self, **options):
        return {**version(self.head), "operations": [deepcopy(self.op)], "protect": self.protect, **options}

    def reject(self, reason=None, action="plan", **params):
        before = self.project.read_bytes()
        result = self.send(action, **self.params(**params))
        self.assertNotEqual(result["status"], "OK", result)
        self.assertFalse(result["committed"])
        self.assertNotIn("plan_hash", result)
        self.assertNotIn("candidate_sha256", result)
        if reason:
            self.assertEqual(result["reason"], reason, result)
        self.assertEqual(self.project.read_bytes(), before)
        return result

    def commit(self, operation_id):
        params = self.params()
        before = self.project.read_bytes()
        plan = self.ok("plan", **params)
        self.assertEqual(self.project.read_bytes(), before)
        self.assertNotIn("do-not-persist", str(plan))
        request = {**params, "operation_id": operation_id, "plan_hash": plan["plan_hash"]}
        self.head = self.ok("apply", **request)
        self.assertEqual(self.head["artifact_sha256"], plan["candidate_sha256"])
        self.assertEqual(self.head["checks"], plan["checks"])
        self.assertTrue(self.ok("apply", **request)["replayed"])
        proof = plan["checks"]["state_pair"]
        self.op.update(op="state_pair.reflow", target=proof["target"])
        return proof

    def export(self, name):
        path = self.root / name
        self.ok("native-build", output=str(path), **version(self.head))
        return path.read_bytes()

    def test_insert_reflow_and_undo(self):
        inserted = self.commit("create")
        first = self.export("initial.pptx")
        original, current = unpack(self.blob), unpack(first)
        self.assertEqual(set(current), set(original))
        self.assertEqual([k for k in current if current[k] != original[k]], [SLIDE])
        self.assertEqual(original[CHART], current[CHART])
        self.assertEqual(original[WORKBOOK], current[WORKBOOK])
        self.assertEqual(current[SLIDE].split(b"<p:cxnSp", 1)[0] + b"<p:extLst/>" +
                         current[SLIDE].split(b"<p:extLst/>", 1)[1], original[SLIDE])
        self.assertEqual(inserted["slot_px"], [90, 205, 600, 420])
        self.assertEqual(inserted["native_ids"], {"edge": "97", "from": "98", "to": "99"})
        self.assertEqual(inserted["route"]["preset"], "line")
        self.assertEqual(inserted["post_edit"], "not_measured")
        self.assertEqual(len(self.head["changed_ids"]), 3)
        self.assertEqual(inserted["target"]["revision"], 2)
        self.assertEqual(inserted["readback"]["whole_path"], "pass")
        self.assertEqual([e["site"] for e in inserted["readback"]["ends"]], [3, 1])
        self.assertTrue(all(e["contact"] == "pass" for e in inserted["readback"]["ends"]))
        self.op["labels"][1] = "处理完成，等待归档"
        revised = self.commit("longer")
        second = self.export("longer.pptx")
        self.assertEqual(revised["frames_px"]["from"], inserted["frames_px"]["from"])
        self.assertGreater(revised["frames_px"]["to"][2], inserted["frames_px"]["to"][2])
        self.assertEqual(revised["target"]["objects"], inserted["target"]["objects"])
        self.assertEqual(revised["names"], inserted["names"])
        self.op["placement"] = "lower"
        shifted = self.commit("lower")
        self.assertEqual(shifted["target"]["pair_id"], inserted["target"]["pair_id"])
        self.assertTrue(shifted["route"]["preset"].startswith("curvedConnector"))
        self.assertGreaterEqual(shifted["readback"]["min_radius_px"], layout.ROUTING["min_radius"])
        self.assertEqual(shifted["frames_px"]["from"], revised["frames_px"]["from"])
        self.assertEqual(shifted["target"]["objects"], revised["target"]["objects"])
        rows = self.ok("object.list", page=2)
        self.assertEqual([o for o in rows["objects"] if o["native_id"] not in shifted["native_ids"].values()],
                         self.rows["objects"])
        for role, number in shifted["native_ids"].items():
            self.assertEqual(shifted["target"]["objects"][role], ref(select(rows, number)))
        self.op.pop("placement")
        noop = self.commit("noop")
        self.assertEqual(self.head["reason"], "no_change")
        self.assertEqual(noop["target"], shifted["target"])
        self.assertEqual(noop["placement"], "lower")
        self.head = self.ok("undo", operation_id="restore", **version(self.head))
        self.assertEqual(self.export("undo.pptx"), second)
        self.assertFalse(self.head["checks"]["state_pair"]["previous_target_valid"])
        self.reject("state_owner_not_current")

    def test_restore_import_and_capability_contract(self):
        for name in ("state_pair.insert", "state_pair.reflow"):
            cap = execute_operation({"schema": SCHEMA, "action": "capabilities", "operation": name})
            self.assertEqual(set(cap["primitives"]), {name})
            self.assertEqual(cap["primitives"][name]["apply_requires"], ["plan_hash"])
        params = self.params()
        self.reject("missing_field", "apply", operation_id="no-plan")
        self.reject("plan_changed", "apply", operation_id="wrong", plan_hash="0"*64)
        plan = self.ok("plan", **params)
        self.reject("plan_changed", "apply", operation_id="new", plan_hash=plan["plan_hash"], protect=[])
        self.commit("create")
        self.reject("revision_changed", **params)
        self.head = self.ok("undo", operation_id="undo", **version(self.head))
        self.assertEqual(self.export("original.pptx"), self.blob)

    def test_reflow_ownership(self):
        initial = deepcopy(self.op)
        saved = self.commit("first")
        self.reject("state_pair_already_present", operations=[initial])
        for mutate in ("revision", "pair_id", "object_id", "binding"):
            op = deepcopy(self.op)
            target = op["target"]
            node = target["objects"]["edge"]
            if mutate == "revision":
                target["revision"] += 1
            elif mutate == "pair_id":
                target["pair_id"] = "other"
            elif mutate == "binding":
                node["binding"][-1] += 1
            else:
                node["object_id"] = "different"
            self.reject("state_target_changed", operations=[op])
        slot = {**self.op["slot"], "divider": self.op["slot"]["footer"], "footer": self.op["slot"]["divider"]}
        self.reject("state_slot_changed", operations=[{**self.op, "slot": slot}])
        for item in saved["target"]["objects"].values():
            self.reject("protected_target", protect=[{"object_id": item["object_id"]}])
        imported = self.export("reimport.pptx")
        row = select(self.ok("object.list"), saved["native_ids"]["to"])
        params = self.params(operations=[operation(row, "其他编辑")])
        self.head = self.ok("apply", operation_id="plain", **params)
        self.reject("state_owner_not_current")
        self.open(unpack(imported))
        self.reject("existing_connector_or_unsupported_shape")
        self.op.update(op="state_pair.reflow", target=saved["target"])
        self.reject("state_owner_not_current")

    def test_narrow_slot_and_obstacle(self):
        self.open(drawing(w=434))
        self.op.update(labels=["待办", "已关闭，等待归档"], font_pt=18)
        result = self.commit("split")
        self.assertEqual(result["lines"]["to"], ["已关闭，", "等待归档"])
        self.assertEqual(result["font_pt"], 18)
        self.assertEqual(result["readback"]["measured_text"]["to"]["required_px"], [176, 112])
        self.assertEqual(len(select(self.ok("object.list"), result["native_ids"]["to"])["runs"]), 2)
        self.open(drawing(extra=block(133, 280, 340, 158, 80)))
        self.op["font_pt"] = 16
        result = self.commit("avoid")
        self.assertGreater(result["search"]["rejected"]["obstacle"], 0)
        self.assertEqual(result["readback"]["whole_path"], "pass")
        self.op.pop("font_pt")
        self.op["placement"] = "upper"
        moved = self.commit("upper")
        self.assertEqual(moved["font_pt"], 16)
        self.assertEqual(moved["readback"]["whole_path"], "pass")
        self.assertLess(moved["frames_px"]["to"][1], moved["frames_px"]["from"][1])

    def test_budget_font_and_geometric_impossibility(self):
        for budget, reason in (({"layouts": 1}, "layout_budget"), ({"routes": 0}, "route_budget")):
            result = self.reject(reason, operations=[{**self.op, "budget": budget}])
            self.assertEqual(result["state_pair"]["status"], "SEARCH_INCOMPLETE")
        with patch.object(layout, "route_connection", return_value={
                "status": "SEARCH_INCOMPLETE", "candidates": 1, "reason": "unresolved"}):
            self.assertEqual(self.reject()["state_pair"]["status"], "SEARCH_INCOMPLETE")
        with patch.object(TestMetrics, "shape", return_value={"status": "unavailable", "reason": "missing"}):
            self.assertEqual(self.reject("glyphs_unmeasured")["state_pair"]["status"], "UNKNOWN")
        response = self.reject("state_slot_too_small", operations=[{**self.op, "labels": ["甲"*40, "乙"*40]}])
        self.assertEqual(response["state_pair"]["status"], "INFEASIBLE")
        short = drawing(w=434)
        short[SLIDE] = short[SLIDE].replace(f'cy="{420*EMU}"'.encode(), f'cy="{100*EMU}"'.encode())
        self.open(short)
        for op in ({**self.op, "placement": "lower"}, {**self.op, "labels": ["待办", "已关闭，等待归档"]}):
            result = self.reject("state_slot_too_small", operations=[op])
            self.assertEqual(result["state_pair"]["status"], "INFEASIBLE")
        self.open(drawing(extra=block(150, 75, 190, 640, 480)))
        response = self.reject("state_slot_covered")
        self.assertEqual(response["state_pair"]["status"], "INFEASIBLE")
        self.assertEqual(response["state_pair"]["blocker"], select(self.rows, 150)["object_id"])

    def test_missing_or_nonfinite_ink_is_unknown_even_when_advance_is_measured(self):
        measured = TestMetrics().shape("实例", layout.FACE, 24, 700)
        for ink in (None, [0., -16., float("nan"), 24.], [0., float("inf"), 48., 24.]):
            result = {**measured, "ink_bounds_relative_to_baseline": ink}
            with self.subTest(ink=ink), patch.object(TestMetrics, "shape", return_value=result):
                refused = self.reject("invalid_ink_bounds")
                self.assertEqual((refused["stage"], refused["state_pair"]["status"]), ("measure", "UNKNOWN"))
                json.dumps(refused, allow_nan=False)

    def test_damaged_font_returns_measurement_failure_before_any_write(self):
        errors = [OSError, RuntimeError, ValueError]
        try:
            from fontTools.ttLib import TTLibError
        except ImportError:
            pass
        else:
            errors.append(TTLibError)
        for error in errors:
            with self.subTest(error=error), patch.object(TestMetrics, "shape", side_effect=error("private path")):
                result = self.reject("glyphs_unmeasured")
                self.assertEqual(result["stage"], "measure")
                self.assertEqual(result["state_pair"]["status"], "UNKNOWN")
                self.assertNotIn("private path", str(result))

    def test_input_is_declarative(self):
        for options in (
            {"geometry": {}}, {"labels": "A"}, {"labels": ["甲", "甲"]}, {"labels": [" 甲", "乙"]},
            {"labels": ["甲\n", "乙"]}, {"labels": ["甲", "乙"*41]}, {"labels": ["甲", 12]},
            {"labels": ["甲", "隐\u200d字"]}, {"placement": "free"}, {"font_pt": 11.99},
            {"font_pt": True}, {"font_pt": 16.123}, {"budget": []}, {"budget": {"routes": True}},
            {"budget": {"layouts": 100001}}, {"budget": {"seconds": 10}}, {"target": {}},
            {"op": "state_pair.reflow"}, {"slot": {**self.op["slot"], "title": 7}},
            {"slot": {**self.op["slot"], "divider": self.op["slot"]["data"]}},
        ):
            with self.subTest(options=options):
                result = self.reject(operations=[{**self.op, **options}])
                self.assertEqual(result["status"], "INVALID_INPUT")
                self.assertEqual(result["index"], 0)
        self.reject("single_state_operation_required", operations=[self.op, self.op])
        self.reject("unsupported_requirement", requirements={"editable_as": "native_text"})
        self.reject("protected_target", protect=[{"page_id": self.op["page_id"]}])
        self.reject("unknown_page", operations=[{**self.op, "page_id": "different"}])
        slots = self.op["slot"]
        wrong = {**slots, "data": slots["heading"], "heading": slots["data"]}
        self.reject("slot_role_mismatch", operations=[{**self.op, "slot": wrong}])
        wrong = {**slots, "divider": slots["footer"], "footer": slots["divider"]}
        self.reject("invalid_slot_roles", operations=[{**self.op, "slot": wrong}])
        self.op["slot"]["data"]["binding"][-1] += 1
        self.reject("slot_binding_changed")

    def test_unverified_source_geometry(self):
        for part, before, after, reason in (
            (SLIDE, b'<a:xfrm>', b'<a:xfrm rot="5400000">', "not_axis_aligned_rectangle"),
            (SLIDE, b'<p:cNvGrpSpPr/>', b'<p:cNvGrpSpPr><a:grpSpLocks noMove="1"/></p:cNvGrpSpPr>', "native_lock"),
            (SLIDE, b'id="85"', b'id="85" hidden="true"', "unsupported_slide_layer"),
            (SLIDE, b'<a:noAutofit/>', b'<a:spAutoFit/>', None),
            (SLIDE, b'<p:sp>', b'<p:sp useBgFill="1">', "unresolved_fill"),
            (SLIDE, "进度概览".encode(), b"A&#xA;B", "unmeasured_source_text"),
            (SLIDE, b'</a:rPr>', b'<a:cs typeface="Arial"/></a:rPr>', "unmeasured_source_text"),
            (SLIDE, b'<a:latin ', b'<a:latin charset="2" ', "unmeasured_source_text"),
            (SLIDE, b'val="172F44"', b'val="FFFFFF"', "indistinguishable_slot_heading"),
            (SLIDE, b'val="172F44"/>', b'val="172F44"><a:alpha val="0"/></a:srgbClr>', "unmeasured_source_text"),
            (SLIDE, b'<a:lstStyle/>', b'<a:lstStyle><a:lvl1pPr marL="9525"/></a:lstStyle>',
             "unmeasured_source_text"),
            (SLIDE, b'sz="1800"', b'sz="9000"', "source_text_overflow"),
            (SLIDE, b'</p:sld>', b'<p:timing/></p:sld>', "unverified_slide_inheritance"),
            (LAYOUT, b'type="blank"', b'type="title"', "unverified_slide_inheritance"),
            (LAYOUT, b"<p:cSld>", b'<p:cSld><mc:AlternateContent><mc:Choice Requires="x"><p:bg><p:bgPr>'
             b'<a:solidFill><a:srgbClr val="000000"/></a:solidFill></p:bgPr></p:bg></mc:Choice>'
             b'<mc:Fallback/></mc:AlternateContent>', "unverified_slide_inheritance"),
            (LAYOUT, b'</p:spTree>', shape(116, "继承").encode()+b'</p:spTree>', "unmeasured_inherited_obstacle"),
            (MASTER, b'idx="1001"', b'idx="1002"', "unverified_slide_background"),
            (MASTER, b'</p:sldMaster>', b'<p:txStyles><p:otherStyle><a:lvl1pPr indent="100000"/></p:otherStyle>'
             b'</p:txStyles></p:sldMaster>', "unverified_text_defaults"),
        ):
            parts = drawing()
            self.assertIn(before, parts[part])
            parts[part] = parts[part].replace(before, after, 1)
            self.open(parts)
            with self.subTest(reason=reason):
                result = self.reject(reason)
                self.assertIn(result["status"], {"CONFLICT", "UNSUPPORTED"})
        self.open(drawing(extra=block(155, 136, 112, 67, 28)))
        self.reject("unverified_slot_overlap")

    def test_chart_decorations_and_theme_override(self):
        parts = drawing()
        parts[RELS] = relationships(("layout", "slideLayout", "../slideLayouts/layout.xml"),
                                    ("chart", "chart", "../charts/chart.xml"),
                                    ("dark", "themeOverride", "../theme/dark.xml"))
        parts["ppt/theme/dark.xml"] = (
            f'<a:themeOverride xmlns:a="{A}"><a:clrScheme><a:lt1><a:srgbClr val="000000"/>'
            '</a:lt1></a:clrScheme></a:themeOverride>').encode()
        self.open(parts)
        self.assertEqual(self.reject("unverified_slide_inheritance")["state_pair"]["status"], "UNKNOWN")
        parts = drawing()
        for decoration in (
            '<a:effectLst><a:outerShdw blurRad="50000" dist="3000000" dir="10800000">'
            '<a:srgbClr val="000000"/></a:outerShdw></a:effectLst>',
            f'<a:ln w="{48*EMU}"><a:solidFill><a:srgbClr val="172F44"/></a:solidFill></a:ln>',
        ):
            extra = f'<c:spPr xmlns:a="{A}">{decoration}</c:spPr></c:chartSpace>'.encode()
            self.open({**parts, CHART: parts[CHART].replace(b"</c:chartSpace>", extra)})
            reason = "unverified_chart_extent" if "outerShdw" in decoration else "unverified_slot_overlap"
            self.assertEqual(self.reject(reason)["state_pair"]["status"], "UNKNOWN")

    def test_cached_white_does_not_override_system_color_role(self):
        theme = "ppt/theme/colors.xml"
        for role in ("window", "windowText", "highlight"):
            parts = drawing()
            color = f'<a:sysClr val="{role}" lastClr="FFFFFF"/>'.encode()
            parts[theme] = parts[theme].replace(b'<a:srgbClr val="FFFFFF"/>', color)
            self.open(parts)
            with self.subTest(role=role):
                if role == "window":
                    self.ok("plan", **self.params())
                else:
                    result = self.reject("unverified_slide_background")
                    self.assertEqual(result["state_pair"]["status"], "UNKNOWN")

    def test_stroke_adds_to_obstacles_but_not_to_slot(self):
        parts = drawing()
        line = f'<a:ln w="{8*EMU}"><a:solidFill><a:srgbClr val="172F44"/></a:solidFill></a:ln>'
        parts[SLIDE] = parts[SLIDE].replace(b"<a:ln><a:noFill/></a:ln>", line.encode(), 1)
        extra = f'<c:spPr xmlns:a="{A}">{line}</c:spPr></c:chartSpace>'.encode()
        parts[CHART] = parts[CHART].replace(b"</c:chartSpace>", extra)
        self.open(parts)
        result = self.ok("plan", **self.params())
        self.assertEqual(result["checks"]["state_pair"]["slot_px"], [90, 205, 600, 420])
        obstacles = result["read_set"]["obstacles_px"]
        self.assertEqual(obstacles[self.op["slot"]["heading"]["object_id"]], [86, 106, 608, 58])
        self.assertEqual(obstacles[self.op["slot"]["data"]["object_id"]], [741, 201, 618, 428])

    def test_modified_candidate_refused_before_commit(self):
        op = {**self.op, "placement": "lower"}
        args = self.params(operations=[op])
        plan = self.ok("plan", **args)
        encode = state.serialize
        for before, after in (
            ('idx="3"', 'idx="0"'), ('type="triangle"', 'type="none"'),
            ('sz="1800"', 'sz="1100"'), ("处理中", "已经改变"), ('name="adj1"', 'name="adj2"'),
            ('marL="0"', 'marL="900000"'),
        ):
            def drift(model):
                fragment = encode(model)
                self.assertIn(before.encode(), fragment)
                return fragment.replace(before.encode(), after.encode(), 1)

            with self.subTest(field=before), patch.object(state, "serialize", drift):
                self.reject(action="apply", operation_id="fail", plan_hash=plan["plan_hash"], **args)
        patch_package = state._candidate

        def changed(*params):
            parts = unpack(patch_package(*params))
            parts[WORKBOOK] += b"wrong"
            return package(parts)

        with patch.object(state, "_candidate", changed):
            self.reject("unexpected_part_change", action="apply", operation_id="fail", plan_hash=plan["plan_hash"], **args)
