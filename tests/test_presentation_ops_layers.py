"""Local native layer transactions and a brute-force oracle independent of the DP."""
from __future__ import annotations

from copy import deepcopy
import hashlib
from itertools import combinations, permutations
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
from presentation_ops import execute_operation
from presentation_ops_common import OpsError, SCHEMA
import presentation_ops_layers as layers
from presentation_ops_layers_order import plan_order
from presentation_ops_native import inspect_bytes
from test_presentation_ops_native import (
    SLIDE, WORKBOOK, fixture, group, operation, package, select, shape, unpack,
)


def rect(number, x, y, text="", *, fill=None, locks="", flags="", w=2000000):
    body = f'<p:txBody><a:bodyPr/><a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:txBody>' if text else ""
    fill = fill or '<a:solidFill><a:srgbClr val="007700"/></a:solidFill>'
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{number}" name="同名" {flags}/>'
            f'<p:cNvSpPr>{locks}</p:cNvSpPr><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="1600000"/>'
            f'</a:xfrm><a:prstGeom prst="rect"/>{fill}<a:ln><a:noFill/></a:ln></p:spPr>{body}</p:sp>')


LABEL_A = rect(47, 1000000, 1200000, "节点甲")
LABEL_B = rect(81, 6200000, 4100000, "节点乙")
PLATE_A = rect(26, 1000000, 1200000)
PLATE_B = rect(59, 6200000, 4100000)
LINK = ('<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="78" name="连线"/>'
        '<p:cNvCxnSpPr><a:stCxn id="47" idx="3"/><a:endCxn id="81" idx="1"/></p:cNvCxnSpPr>'
        '<p:nvPr/></p:nvCxnSpPr><p:spPr><a:xfrm><a:off x="3000000" y="2000000"/>'
        '<a:ext cx="3200000" cy="2900000"/></a:xfrm><a:prstGeom prst="curvedConnector3"/>'
        '</p:spPr></p:cxnSp>')
IDS = (47, 81, 59, 26)
FRAGMENTS = dict(zip(IDS, (LABEL_A, LABEL_B, PLATE_B, PLATE_A)))
WINDOW = "\r\n  ".join(FRAGMENTS.values())


def sample(contents=WINDOW, *, link=LINK, **options):
    # The selected window is neither a page nor a suffix. Slide2 is displayed first.
    parts = fixture(target=link + contents + shape(99, "HTR Group 100"), **options)
    main = "ppt/presentation.xml"
    parts[main] = parts[main].replace(
        b'<p:sldId id="256" r:id="a"/><p:sldId id="257" r:id="b"/>',
        b'<p:sldId id="257" r:id="b"/><p:sldId id="256" r:id="a"/>').replace(
        b"</p:presentation>", b'<p:sldSz cx="12192000" cy="6858000"/></p:presentation>')
    return parts


def layer_op(index, *, ids=IDS):
    rows = [select(index, key, page=1) for key in ids]
    a, b, y, x = keys = [r["object_id"] for r in rows]
    groups = [[x, a], [y, b]]
    return {"op": "layer.compose", "page_id": rows[0]["page_id"],
            "members": [{"object_id": r["object_id"], "binding": r["binding"]} for r in reversed(rows)],
            "can_flip": list(map(list, combinations(keys, 2))), "groups": groups,
            "allow_overlap": deepcopy(groups), "allow_group": deepcopy(groups)}


def call_args(action, **kwargs):
    return {"schema": SCHEMA, "action": action, **kwargs}


def version(receipt):
    return {"base_revision": receipt["current_revision"], "project_id": receipt["project_id"],
            "manifest_hash": receipt["manifest_hash"]}


def compose(parts, *, overrides=None):
    original = package(parts)
    index = inspect_bytes(original, "technical")
    op = {**layer_op(index), **(overrides or {})}
    return layers.compose_bytes(original, "technical", [op], [], {})


class LayerTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="native-layers-")
        self.addCleanup(work.cleanup)
        self.path = Path(work.name)
        self.project = self.path / "local.htrops"
        self.source = self.path / "源.pptx"
        self.original = package(sample())
        self.source.write_bytes(self.original)
        head = self.success(call_args("native-import", input=str(self.source), project=str(self.project)))
        self.base = version(head)
        self.source.unlink()
        self.rows = self.success(call_args("object.list", project=str(self.project), **self.base))
        self.op = layer_op(self.rows)
        self.protect = [{"object_id": select(self.rows, 4, page=1)["object_id"], "include_dependencies": True},
                        {"page_id": head["pages"][1]["page_id"]}]
        self.plan = call_args("plan", **self.base, project=str(self.project),
                              operations=[self.op], protect=self.protect)
        self.initial = self.project.read_bytes()

    def success(self, value):
        result = execute_operation(value)
        self.assertEqual(result["status"], "OK", result)
        return result

    def reject(self, value, reason=None):
        before = self.project.read_bytes()
        result = execute_operation(value)
        self.assertNotEqual(result["status"], "OK", result)
        self.assertFalse(result["committed"])
        if reason:
            self.assertEqual(result["reason"], reason, result)
        self.assertEqual(before, self.project.read_bytes())
        return result

    def test_apply_export_undo(self):
        plan = self.success(self.plan)
        self.assertEqual(self.initial, self.project.read_bytes())
        layer = plan["checks"]["layer"]
        self.assertEqual((layer["status"], layer["cost"]), ("OPTIMAL", 4))
        self.assertEqual(layer["inverse_xml_sha256"], hashlib.sha256(unpack(self.original)[SLIDE]).hexdigest())
        self.assertEqual(plan["read_set"]["adapter"], "native-layers.v1")
        self.assertEqual(len(plan["allowed_write_set"]), 6)
        self.assertEqual(layer["post_edit"], "not_measured")
        self.assertEqual([g["native_id"] for g in layer["groups"]], ["101", "102"])
        req = {**self.plan, "action": "apply", "operation_id": "edit", "plan_hash": plan["plan_hash"]}
        saved = self.success(req)
        self.assertEqual(saved["checks"], plan["checks"])
        self.assertEqual(saved["current_revision"], 2)
        self.assertEqual(saved["changed_parts"], [SLIDE])
        self.assertEqual(saved["artifact_sha256"], plan["candidate_sha256"])
        self.assertEqual(set(saved["changed_ids"]), {m["object_id"] for m in self.op["members"]})
        result = self.success(call_args("object.list", project=str(self.project), **version(saved)))
        for item in layer["mapping"]:
            old = select(self.rows, item["native_id"], page=1)
            new = select(result, item["native_id"], page=1)
            self.assertNotEqual(old["object_id"], new["object_id"])
            self.assertEqual(item["old_object_id"], old["object_id"])
            self.assertEqual(item["new_object_id"], new["object_id"])
            self.assertEqual(item["new_binding"], new["binding"])
            self.assertEqual(new["parent_id"], item["new_parent_id"])
            self.assertEqual(new["sibling_index"], int(bool(new["runs"])))
            self.assertEqual(item["new_run_ids"], [r["run_id"] for r in new["runs"]])
        for key in (4, 78, 99):
            self.assertEqual(select(self.rows, key, page=1)["object_id"], select(result, key, page=1)["object_id"])
        link, = layer["connections"]
        self.assertEqual([(e["native_id"], e["site"], e["max_error_emu"]) for e in link["ends"]],
                         [("47", 3, 0), ("81", 1, 0)])
        self.assertEqual([e["object_id"] for e in link["ends"]],
                         [select(result, key, page=1)["object_id"] for key in (47, 81)])
        output = self.path / "export.pptx"
        self.success(call_args("native-build", project=str(self.project), output=str(output), **version(saved)))
        archive = unpack(output.read_bytes())
        original = unpack(self.original)
        self.assertEqual(set(archive), set(original))
        self.assertEqual([name for name in archive if original[name] != archive[name]], [SLIDE])
        self.assertEqual(archive[WORKBOOK], original[WORKBOOK])
        for fragment in [LINK, *FRAGMENTS.values()]:
            self.assertEqual(archive[SLIDE].count(fragment.encode()), 1)
        self.reject({**self.plan, **version(saved)}, "unknown_object")
        old_text = operation(select(self.rows, 47, page=1))
        self.reject({**self.plan, **version(saved), "operations": [old_text]}, "unknown_object")
        self.success({**self.plan, **version(saved), "operations": [operation(select(result, 47, page=1))]})
        self.assertTrue(self.success(req)["replayed"])
        self.reject({**req, "operations": [{**self.op, "budget": 4000}]}, "operation_id_reused")
        undo = self.success(call_args("undo", project=str(self.project), operation_id="undo", **version(saved)))
        self.assertEqual(undo["artifact_sha256"], hashlib.sha256(self.original).hexdigest())
        self.assertEqual(undo["checks"]["layer"]["status"], "RESTORED")
        self.assertEqual(undo["checks"]["layer"]["mapping"][0]["new_object_id"],
                         layer["mapping"][0]["old_object_id"])
        replay = self.success(req)
        self.assertEqual((replay["current_revision"], replay["result_revision"]), (3, 2))
        self.assertEqual(self.success(call_args("object.list", project=str(self.project),
                                               **version(undo)))["objects"], self.rows["objects"])
        self.reject({**req, "operation_id": "retry"}, "revision_changed")

    def test_permissions(self):
        groups = self.op["groups"]
        allowed = self.op["can_flip"]
        cases = [
            ({"can_flip": []}, "PROTECTED_CONFLICT"),
            ({"can_flip": [], "requestable": allowed}, "NEEDS_PERMISSION"),
            ({"allow_group": []}, "NEEDS_PERMISSION"),
            ({"allow_overlap": groups[:1]}, "INFEASIBLE"),
            ({"must_below": [groups[0][::-1]]}, "INFEASIBLE"),
            ({"budget": 1}, "SEARCH_INCOMPLETE"),
        ]
        for options, status in cases:
            with self.subTest(options=options):
                result = self.reject({**self.plan, "operations": [{**self.op, **options}]})
                self.assertEqual(result["layer"]["status"], status)
                self.assertNotIn("order", result["layer"])
                self.assertNotIn("plan_hash", result)
                self.assertNotIn("candidate_sha256", result)
                if "requestable" in options:
                    grants = result["layer"]["needed_permissions"]
                    self.assertEqual(len(grants), 4)
                    authorized = self.success({**self.plan, "operations": [{**self.op, "can_flip": grants}]})
                    self.assertEqual(authorized["checks"]["layer"]["flips"], grants)
                if "allow_group" in options:
                    self.assertEqual(result["layer"]["needed_groups"], groups)

    def test_projection_replay_and_stale_bindings(self):
        # Static permission allows plates past labels. Neither the label pair
        # nor the plate pair may cross until the second, grouping request.
        (x, a), (y, b) = self.op["groups"]
        static = {**self.op, "must_below": self.op["groups"], "groups": [], "allow_group": [],
                  "can_flip": [[a, x], [a, y], [b, x], [b, y]]}
        params = {**self.plan, "operations": [static]}
        plan = self.success(params)
        self.assertEqual(plan["checks"]["layer"]["cost"], 4)
        self.assertEqual(plan["checks"]["layer"]["order"], [y, x, a, b])
        self.assertTrue(all(item["new_object_id"] == item["old_object_id"]
                            for item in plan["checks"]["layer"]["mapping"]))
        req = {**params, "action": "apply", "operation_id": "static"}
        self.reject(req, "missing_field")
        self.reject({**req, "plan_hash": "0"*64}, "plan_changed")
        self.reject({**req, "plan_hash": plan["plan_hash"], "protect": []}, "plan_changed")
        req.update(plan_hash=plan["plan_hash"])
        saved = self.success({**req, "return": ["changed_ids"]})
        self.assertNotIn("checks", saved)
        self.assertEqual(self.success(req)["checks"], plan["checks"])
        current = version(saved)
        self.reject({**params, **current}, "layer_binding_changed")
        rows = self.success(call_args("object.list", project=str(self.project), **current))
        updated = layer_op(rows)
        next_plan = self.success({**self.plan, **current, "operations": [updated]})
        self.assertEqual(next_plan["checks"]["layer"]["cost"], 2)
        static["members"] = updated["members"]
        noop = self.success({**params, **current})
        self.assertEqual(noop["changed_ids"], [])
        self.assertEqual(noop["candidate_sha256"], saved["artifact_sha256"])
        kept = self.success({**req, **current, "operation_id": "noop", "plan_hash": noop["plan_hash"]})
        self.assertEqual((kept["reason"], kept["current_revision"], kept["committed"]), ("no_change", 2, False))

    def test_registry_and_cli(self):
        cap = self.success(call_args("capabilities", operation="layer.compose"))
        self.assertEqual(set(cap["primitives"]), {"layer.compose"})
        primitive = cap["primitives"]["layer.compose"]
        self.assertEqual(primitive["max_target_objects"], 16)
        self.assertEqual(primitive["apply_requires"], ["plan_hash"])
        example = primitive["example"]
        self.reject({**self.plan, "operations": [example]}, "unknown_page")
        for action in ("plan", "apply"):
            found = self.success(call_args("capabilities", operation=action))
            self.assertEqual(found["primitives"]["layer.compose"], primitive)
            self.assertEqual(found["primitives"]["text.run"]["max_target_objects"], 1)
        request_file = self.path / "request.json"
        request_file.write_text(json.dumps(self.plan), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "report_engine.py"),
                                 "ops", "--request", str(request_file)], cwd=self.path,
                                capture_output=True, encoding="utf-8", timeout=45)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout), self.success(self.plan))

    def test_strict_contract_and_protection(self):
        members = self.op["members"]
        pair = self.op["groups"][0]
        key = pair[1]
        for options in (
            {"members": members[:1]}, {"members": members*5}, {"members": [*members, members[0]]},
            {"members": [*members[1:], {**members[0], "raw": "<p:sp/>"}]},
            {"members": [*members[1:], {**members[0], "binding": [False]}]},
            {"groups": []}, {"groups": [pair, pair[::-1]]}, {"groups": [pair, self.op["can_flip"][0]]},
            {"can_flip": [pair, pair[::-1]]}, {"allow_overlap": [[key, key]]},
            {"must_below": [["missing", key]]}, {"must_below": [pair, pair]}, {"requestable": [[True, key]]},
            {"allow_group": [self.op["can_flip"][0]]}, {"allow_group": [pair[:1]]},
            {"can_flip": (pair,)}, {"requestable": {}}, {"budget": False}, {"budget": -1},
            {"budget": 65537}, {"budget": 1.0}, {"order": members},
        ):
            with self.subTest(options=options):
                result = self.reject({**self.plan, "operations": [{**self.op, **options}]})
                self.assertEqual(result["status"], "INVALID_INPUT")
                self.assertEqual(result["index"], 0)
        text = operation(select(self.rows, 47, page=1))
        for batch in ([self.op, self.op], [text, self.op], [self.op, text]):
            self.reject({**self.plan, "operations": batch}, "single_layer_operation_required")
        for requirements in ({"editable_as": "native_text"}, {"allow_loss": True}):
            self.reject({**self.plan, "requirements": requirements}, "unsupported_requirement")
        self.success({**self.plan, "requirements": {"editable_as": "native_shapes", "allow_loss": False}})
        for protect in ({"page_id": self.op["page_id"]}, {"object_id": key},
                        {"object_id": select(self.rows, 78, page=1)["object_id"], "include_dependencies": True}):
            self.reject({**self.plan, "protect": [protect]}, "protected_target")
        broken = deepcopy(self.plan)
        broken["operations"][0]["members"][0]["binding"][-1] -= 1
        self.reject(broken, "layer_binding_changed")
        partial = {**self.op, "members": [members[0], members[-1]], "groups": [pair],
                   "allow_overlap": [pair], "allow_group": [pair], "can_flip": [pair]}
        self.reject({**self.plan, "operations": [partial]}, "noncontiguous_selection")

    def test_candidate_guard_rejects_cross_part_member_and_wrapper_drift(self):
        plan = self.success(self.plan)
        request = {**self.plan, "action": "apply", "operation_id": "verify", "plan_hash": plan["plan_hash"]}
        original = layers._candidate

        def extra(*args):
            parts = unpack(original(*args))
            parts[WORKBOOK] += b"stale"
            return package(parts)

        with patch.object(layers, "_candidate", extra):
            self.reject(request, "unexpected_part_change")
        writer = layers._patch
        for old, new, reason in (
            ("节点甲", "换字", "member_changed"),
            ('<htra:chOff x="1000000"', '<htra:chOff x="1000001"', "non_identity_group"),
            ("</htrp:nvGrpSpPr>", "<p:extLst/></htrp:nvGrpSpPr>", "group_wrapper_changed"),
            ('name="连线"', 'name="额外改动"', "outside_window_changed"),
        ):
            def drift(*args):
                value = writer(*args)
                self.assertIn(old.encode(), value)
                return value.replace(old.encode(), new.encode(), 1)

            with self.subTest(old=old), patch.object(layers, "_patch", drift):
                self.reject(request, reason)


class GeometryTests(unittest.TestCase):
    def refused(self, parts, reason):
        with self.assertRaises(OpsError) as pending:
            compose(parts)
        self.assertEqual(pending.exception.reason, reason)

    def test_ownership_and_connector_geometry(self):
        # The transparent text itself cannot be the physical snap target.
        for fill in ("<a:noFill/>", '<a:solidFill><a:srgbClr val="007700"><a:alpha val="0"/>'
                     '</a:srgbClr></a:solidFill>'):
            text = rect(47, 1000000, 1200000, "节点甲", fill=fill)
            content = WINDOW.replace(LABEL_A, text)
            self.refused(sample(content), "wrong_physical_target")
            to_plate = LINK.replace('id="47"', 'id="26"')
            candidate, proof = compose(sample(content, link=to_plate))
            self.assertIn(text.encode(), unpack(candidate)[SLIDE])
            self.assertEqual(proof["checks"]["layer"]["connections"][0]["ends"][0]["native_id"], "26")
            self.refused(sample(link=to_plate), "wrong_physical_target")
        for link, reason in (
            (LINK.replace('x="3000000"', 'x="3000002"'), "connector_detached"),
            (LINK.replace('idx="3"', 'idx="0"'), "connector_detached"),
            (LINK.replace('idx="3"', 'idx="4"'), "invalid_connection_site"),
            (LINK.replace('<a:endCxn id="81" idx="1"/>', ""), "unverified_connector"),
            (LINK.replace('curvedConnector3', 'ellipse'), "unverified_connector_preset"),
            (LINK.replace("<a:xfrm>", '<a:xfrm rot="30000">'), "unsupported_rotation"),
            (LINK.replace("<a:xfrm>", '<a:xfrm flipV="1">'), "connector_detached"),
        ):
            with self.subTest(link=link):
                self.refused(sample(link=link), reason)
        flipped = LINK.replace("<a:xfrm>", '<a:xfrm flipH="true" flipV="1">').replace(
            '<a:stCxn id="47" idx="3"/><a:endCxn id="81" idx="1"/>',
            '<a:stCxn id="81" idx="1"/><a:endCxn id="47" idx="3"/>')
        _, proof = compose(sample(link=flipped))
        start, end = proof["checks"]["layer"]["connections"][0]["ends"]
        self.assertEqual([start["native_id"], end["native_id"]], ["81", "47"])

    def test_locked_hidden_ambiguous_and_unknown_sources(self):
        for lock in ("noGrp", "noMove", "noSelect", "noResize", "noTextEdit"):
            locked = rect(47, 1000000, 1200000, "甲", locks=f'<a:spLocks {lock}="1"/>')
            self.refused(sample(WINDOW.replace(LABEL_A, locked)), "native_lock")
        for old, new, reason in (
            (b"<p:cNvGrpSpPr/>", b'<p:cNvGrpSpPr><a:grpSpLocks noMove="1"/></p:cNvGrpSpPr>', "native_lock"),
            (b'id="1" name="root"', b'id="47" name="root"', "invalid_package"),
            (b'<p:grpSpPr/>', b'<p:grpSpPr><a:xfrm rot="5400000"/></p:grpSpPr>', "non_identity_group"),
        ):
            parts = sample()
            parts[SLIDE] = parts[SLIDE].replace(old, new, 1)
            self.refused(parts, reason)
        self.refused(sample(attrs='show="0"'), "hidden_page")
        self.refused(sample(extra='<p:timing><p:spTgt spid="47"/></p:timing>'), "animated_slide")
        self.refused(sample(group(89, WINDOW)), "nested_layer")
        branch = f'<mc:AlternateContent><mc:Choice Requires="x">{WINDOW}</mc:Choice></mc:AlternateContent>'
        self.refused(sample(branch, link=""), "conditional_branch")
        self.refused(sample(WINDOW.replace(LABEL_B, "<!--keep-->" + LABEL_B)), "unselected_xml_in_window")
        self.refused(sample(WINDOW.replace(LABEL_B, "<p:extLst/>" + LABEL_B)), "unselected_xml_in_window")
        self.refused(sample(WINDOW.replace(LABEL_B, shape(107, "保留") + LABEL_B)), "noncontiguous_selection")
        for substitute, reason in (
            (LABEL_A.replace("<p:nvPr/>", "<p:nvPr><p:ph/></p:nvPr>"), "unresolved_placeholder"),
            (LABEL_A.replace('id="47"', 'id="47" hidden="true"'), "hidden_layer"),
            (LABEL_A.replace("rect", "ellipse"), "not_axis_aligned_rectangle"),
            (LABEL_A.replace("<a:xfrm>", '<a:xfrm flipH="1">'), "not_axis_aligned_rectangle"),
            (LABEL_A.replace('x="1000000"', 'x="-1"'), "layer_out_of_bounds"),
            (LABEL_A.replace('cx="2000000"', 'cx="12000000"'), "layer_out_of_bounds"),
            (LABEL_A.replace('cx="2000000"', 'cx="0"'), "layer_out_of_bounds"),
            (LABEL_A.replace("节点甲", " "), "invalid_plate_label_pair"),
            (LABEL_A.replace('y="1200000"', 'y="1200001"'), "invalid_plate_label_pair"),
            (LABEL_A.replace('srgbClr', 'schemeClr'), "unresolved_fill"),
            (LABEL_A.replace("<a:r>", '<a:r><a:rPr><a:hlinkClick r:id="link"/></a:rPr>'),
             "complex_layer_dependency"),
        ):
            with self.subTest(reason=reason):
                self.refused(sample(WINDOW.replace(LABEL_A, substitute)), reason)

    def test_nonstandard_prefixes_and_local_subset(self):
        parts = sample()
        for old, new in ((b'xmlns:p=', b'xmlns:z='), (b'p:', b'z:'),
                         (b'xmlns:a=', b'xmlns:htrp='), (b'a:', b'htrp:')):
            if old in (b'p:', b'a:'):
                for prefix in (b'<', b'</'):
                    parts[SLIDE] = parts[SLIDE].replace(prefix+old, prefix+new)
            else:
                parts[SLIDE] = parts[SLIDE].replace(old, new)
        value, proof = compose(parts)
        self.assertIn(b"<htr_p:grpSp", unpack(value)[SLIDE])
        self.assertEqual(proof["checks"]["layer"]["world_frames"], "pass")
        source = package(sample(PLATE_A + LABEL_A + PLATE_B + LABEL_B))
        index = inspect_bytes(source, "local")
        op = layer_op(index)
        selected = op["groups"][:1]
        op.update(members=[m for m in op["members"] if m["object_id"] in selected[0]],
                  groups=selected, allow_group=selected, allow_overlap=selected, can_flip=[])
        _, proof = layers.compose_bytes(source, "local", [op], [], {})
        self.assertEqual(len(proof["checks"]["layer"]["groups"]), 1)
        self.assertEqual(proof["checks"]["layer"]["cost"], 0)
        self.assertEqual(len(proof["checks"]["layer"]["connections"][0]["ends"]), 2)

    def test_partial_window_checks_both_physical_owners(self):
        # Only the first pair is selected. Both possible endpoints of the
        # second pair have identical coordinates, but only one is physical.
        def partial(pair, target):
            content = PLATE_A + LABEL_A + pair
            link = LINK.replace('id="81"', f'id="{target}"')
            source = package(sample(content, link=link))
            op = layer_op(inspect_bytes(source, "local"))
            group = op["groups"][:1]
            op.update(members=[m for m in op["members"] if m["object_id"] in group[0]],
                      groups=group, allow_group=group, allow_overlap=group, can_flip=[])
            return layers.compose_bytes(source, "local", [op], [], {})

        transparent = rect(81, 6200000, 4100000, "节点乙", fill="<a:noFill/>")
        for label, expected, wrong in ((LABEL_B, "81", "59"), (transparent, "59", "81")):
            with self.subTest(expected=expected):
                candidate, proof = partial(PLATE_B + label, expected)
                self.assertIn((PLATE_B + label).encode(), unpack(candidate)[SLIDE])
                ends = proof["checks"]["layer"]["connections"][0]["ends"]
                self.assertEqual(ends[1]["native_id"], expected)
                with self.assertRaises(OpsError) as failure:
                    partial(PLATE_B + label, wrong)
                self.assertEqual(failure.exception.reason, "wrong_physical_target")
                self.assertEqual(failure.exception.details["expected"], ends[1]["object_id"])
        for pair, reason in (
            (PLATE_B + LABEL_B + rect(90, 6200000, 4100000), "ambiguous_plate_owner"),
            (LABEL_B + PLATE_B, "unverified_plate_order"),
        ):
            with self.subTest(reason=reason):
                with self.assertRaises(OpsError) as failure:
                    partial(pair, "81")
                self.assertEqual(failure.exception.reason, reason)

    def test_unverified_fill_resize_and_inherited_effects(self):
        style = '<p:style><a:effectRef idx="2"><a:schemeClr val="accent1"/></a:effectRef></p:style>'
        for old, new, reason in (
            ("<p:sp>", '<p:sp useBgFill="true">', "unresolved_fill"),
            ("<a:bodyPr/>", "<a:bodyPr><a:spAutoFit/></a:bodyPr>", "complex_layer_style"),
            ("<a:bodyPr/>", '<a:bodyPr><a:prstTxWarp prst="textWave1"><a:avLst/></a:prstTxWarp>'
             '</a:bodyPr>', "complex_layer_style"),
            ("<a:r>", '<a:r><a:rPr><a:effectLst><a:outerShdw dist="5000000" dir="0">'
             '<a:srgbClr val="333333"/></a:outerShdw></a:effectLst></a:rPr>', "complex_layer_style"),
            ("<a:r>", "<a:r><a:rPr><a:blipFill><a:blip/></a:blipFill></a:rPr>", "complex_layer_dependency"),
            ("</p:spPr>", "</p:spPr>" + style, "unresolved_source_effects"),
        ):
            with self.subTest(reason=reason):
                self.refused(sample(WINDOW.replace(LABEL_A, LABEL_A.replace(old, new))), reason)
        plain = LABEL_A.replace("</p:spPr>", "<a:effectLst/></p:spPr>" + style)
        _, proof = compose(sample(WINDOW.replace(LABEL_A, plain)))
        self.assertEqual(proof["checks"]["layer"]["world_frames"], "pass")

    def test_full_window_and_outline_bounds(self):
        parts = sample("".join(rect(key, i*700000, 200000, w=600000)
                               for i, key in enumerate(range(120, 136))), link="")
        data = package(parts)
        index = inspect_bytes(data, "local")
        rows = [select(index, k, page=1) for k in range(120, 136)]
        keys = [r["object_id"] for r in rows]
        op = {"op": "layer.compose", "page_id": rows[0]["page_id"],
              "members": [{"object_id": r["object_id"], "binding": r["binding"]} for r in rows],
              "must_below": list(map(list, zip(keys[1:], keys))),
              "can_flip": list(map(list, combinations(keys, 2)))}
        candidate, report = layers.compose_bytes(data, "local", [op], [], {})
        self.assertEqual(report["checks"]["layer"]["cost"], 120)
        new = inspect_bytes(candidate, "local")
        self.assertEqual([r["object_id"] for r in new["objects"] if r["object_id"] in keys], keys[::-1])
        for number, reason in ((120, "layer_out_of_bounds"), (121, "layer_overlap_forbidden")):
            old = rect(number, (number-120)*700000, 200000, w=600000)
            visible = old.replace("<a:ln><a:noFill/></a:ln>", '<a:ln w="200001">'
                                  '<a:solidFill><a:srgbClr val="333333"/></a:solidFill></a:ln>')
            modified = {**parts, SLIDE: parts[SLIDE].replace(old.encode(), visible.encode())}
            with self.assertRaises(OpsError) as pending:
                layers.compose_bytes(package(modified), "local", [op], [], {})
            self.assertEqual(pending.exception.reason, reason)


class SolverTests(unittest.TestCase):
    def test_against_permutation_oracle(self):
        rng = random.Random(12893)
        counts = set()
        for n in range(2, 8):
            for _ in range(24):
                ids = rng.sample(range(1, 400), n)
                pairs = list(combinations(ids, 2))
                policy = [rng.randrange(3) for pair in pairs]
                can = [pair for pair, mode in zip(pairs, policy) if mode == 1]
                may = [pair for pair, mode in zip(pairs, policy) if mode == 2]
                perm = rng.sample(ids, n)
                groups = list(zip(perm[::2], perm[1::2]))[:rng.randrange(n//2+1)]
                required = [tuple(rng.sample(ids, 2)) for _ in range(rng.randrange(1, 5))]
                result = plan_order(ids, groups, required, can, may)
                feasible, candidates = False, []
                for order in permutations(ids):
                    pos = {v: i for i, v in enumerate(order)}
                    if (any(pos[a] >= pos[b] for a, b in required)
                            or any(pos[b] != pos[a]+1 for a, b in groups)):
                        continue
                    feasible = True
                    flips = [(a, b) for a, b in pairs if pos[a] > pos[b]]
                    if set(flips) - set(can) - set(may):
                        continue
                    grants = [pair for pair in flips if pair in may]
                    candidates.append((len(grants), len(flips), tuple(ids.index(k) for k in order),
                                       order, grants))
                if candidates:
                    cost, inversions, _, best, missing = min(candidates)
                    expected = "NEEDS_PERMISSION" if cost else "OPTIMAL"
                    self.assertEqual(result.get("cost", result.get("projected_cost")), inversions)
                    if missing:
                        self.assertEqual(result["needed_permissions"], list(map(list, missing)))
                        self.assertNotIn("order", result)
                        result2 = plan_order(ids, groups, required, can+missing, may)
                        self.assertEqual(result2["order"], list(best))
                    else:
                        self.assertEqual(result["order"], list(best))
                else:
                    expected = "PROTECTED_CONFLICT" if feasible else "INFEASIBLE"
                self.assertEqual(result["status"], expected)
                counts.add(expected)
        self.assertEqual(counts, {"NEEDS_PERMISSION", "OPTIMAL", "PROTECTED_CONFLICT", "INFEASIBLE"})

    def test_budget_and_sixteen_members(self):
        order = list(range(16, 0, -1))
        reversals = list(zip(order[1:], order))
        allowed = list(combinations(order, 2))
        for budget in (0, 1, 15):
            self.assertEqual(plan_order(order, [], reversals, allowed, budget=budget),
                             {"status": "SEARCH_INCOMPLETE", "expanded": budget})
        result = plan_order(order, [], reversals, allowed, budget=16)
        self.assertEqual(result["order"], order[::-1])
        self.assertEqual(result["cost"], 120)
        self.assertEqual(plan_order(order, [], [*reversals, (16, 1)], [], budget=0)["status"], "INFEASIBLE")
