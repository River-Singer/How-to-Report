"""Check saved paths against other text frames, independent of z order and arrow ink."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Any
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SRC = Path(__file__).resolve().parents[1] / "skill-src"
HTR = SRC / "how-to-report/scripts"
sys.path[:0] = [str(HTR), str(SRC / "shared/scripts")]

from pptx_facts import inspect_pptx_facts
from pptx_visibility import drawing_layers
from presentation_curve_geometry import box_contact, hits_box
from presentation_doctor import run_doctor
from test_curve_readback import curve, PX
from test_pptx_audience_gate import group, package, shape, slide

CROSS = "DOC_ROUTE_TEXT_FRAME_CONTACT"
GAP = "DOC_ROUTE_TEXT_CLEARANCE"
UNKNOWN = "DOC_ROUTE_TEXT_UNVERIFIED"
KEY = "route_text_clearance"


def stroke(xml, w=2*PX):
    return xml.replace("</p:spPr>", f'<a:ln w="{w}"/></p:spPr>')


def line(**kwargs):
    return stroke(curve(w=200*PX, h=0, **kwargs).replace("curvedConnector3", "line"))


def label(key=3, *, x=154, y=92, dy=0, **kwargs):
    return shape(key, "编号", box=(x*PX, y*PX+dy, 40*PX, 18*PX), **kwargs)


class RouteTextTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "after.pptx"

    def report(self, nodes, gap=6, **kwargs):
        package(self.path, {7: slide(nodes)})
        return run_doctor(pptx_path=self.path, run_preflight=False, route_text_clearance=gap, **kwargs)

    def test_closed_stroke_boundary_one_emu_and_noninteger_margins(self):
        # y=100px, width=2px. The frame and the padded frame both have closed edges.
        for y, dy, gap, code in [(100, 0, 6, CROSS), (100, 1, 6, GAP), (107, 0, 6, GAP),
                                 (107, 1, 6, None), (101, 0, 0, GAP), (101, 1, 0, None),
                                 (101, 1905, 0.2, GAP), (101, 1906, 0.2, None)]:
            with self.subTest(y=y, dy=dy, gap=gap):
                report = self.report(line() + label(y=y, dy=dy), gap)
                summary = report["ooxml_stats"][KEY]
                self.assertEqual(summary["checked_pairs"], 1)
                self.assertEqual(summary["required_px"], gap)
                self.assertEqual(summary["status"], "failed" if code else "pass")
                self.assertEqual(summary["frame_contacts"], int(code == CROSS))
                self.assertEqual(summary["clearance_conflicts"], int(code == GAP))
                self.assertEqual([b["code"] for b in report["blockers"]], [code] if code else [])
                if code:
                    issue, = report["blockers"]
                    self.assertEqual((issue["block_id"], issue["actual"]["text_native_id"]), ("10", "3"))
                    self.assertIn("--route-text-clearance", issue["verify_cmd"])
                self.assertNotIn("route_radius", report["ooxml_stats"])

    def test_native_curved_segment_midpoint_and_clear_control_hull(self):
        bend = stroke(curve(2, w=120*PX, h=80*PX))
        # The midpoint is (182.5,125). Neither endpoint touches this text.
        mid = label(x=170, y=120)
        for nodes in (bend + mid, mid + bend):
            report = self.report(nodes, route_min_radius=8)
            self.assertEqual(report["ooxml_stats"]["route_radius"]["status"], "pass")
            row, = report["ooxml_stats"][KEY]["connectors"]
            self.assertEqual(row["findings"][0]["status"], "frame_contact")
            self.assertEqual(row["stroke_px"], 2)
            self.assertEqual(row["padding_px"], 7)
            self.assertEqual(row["excluded_endpoint_ids"], [])
            self.assertFalse(row["both_contact"])
        # Still within the control box but far from the cubic.
        clear = self.report(bend + label(x=105, y=155))
        self.assertEqual(clear["ooxml_stats"][KEY]["status"], "pass")

    def test_binding_requires_contact_and_never_excludes_an_entire_group(self):
        refs = '<a:stCxn id="7" idx="3"/><a:endCxn id="8" idx="1"/>'
        nodes = label("007", x=60, y=91) + label(8, x=300, y=91)
        edge = line(refs=refs)
        for delta, expect in ((0, []), (10, ["7"])):
            shifted = edge.replace(f'x="{100*PX}"', f'x="{100*PX-delta}"').replace(
                f'cx="{200*PX}"', f'cx="{200*PX+delta}"')
            report = self.report(shifted + nodes + label(y=164))
            row, = report["ooxml_stats"][KEY]["connectors"]
            self.assertEqual(row["excluded_endpoint_ids"], ["8"] if delta else ["7", "8"])
            self.assertEqual([v["text_native_id"] for v in row["findings"]], expect)
            self.assertEqual(row["checked_pairs"], 2 if delta else 1)
        report = self.report(group(nodes + label() + edge))
        row, = report["ooxml_stats"][KEY]["connectors"]
        self.assertEqual(row["excluded_endpoint_ids"], ["7", "8"])
        self.assertEqual(row["findings"][0]["text_native_id"], "3")
        self.assertEqual(row["findings"][0]["status"], "frame_contact")
        self.assertEqual(row["checked_pairs"], 1)

    def test_reordered_hidden_rotated_and_multiline(self):
        vertical = line(rotation=90).replace('"line"', '"straightConnector1"')
        double = label(x=183, y=121).replace("</a:p>", "</a:p><a:p><a:r><a:t>行</a:t></a:r></a:p>")
        package(self.path, {7: slide(vertical + double), 9: slide(line() + label(), show=False),
                            2: slide(group(line(key=71) + label(), hidden=True) + label(4, y=145)
                                     + line() + label(5, hidden=True))}, order=[2, 9, 7])
        report = run_doctor(pptx_path=self.path, route_text_clearance=6)
        summary = report["ooxml_stats"][KEY]
        self.assertEqual(summary["checked_pairs"], 2)
        self.assertEqual([r["page_index"] for r in summary["connectors"]], [1, 3])
        issue, = report["blockers"]
        self.assertEqual((issue["code"], issue["page_id"]), (CROSS, "slide-03"))
        self.assertEqual(issue["actual"]["slide_part"], "ppt/slides/slide7.xml")

    def test_missing_ambiguous_hidden_or_unsupported_cannot_pass(self):
        for nodes in (line(), label(), line() + label(rot=30*60000), line() + label() + label(),
                      line() + label(y=178).replace('rot="0"', 'rot="0_0"'),
                      line() + label(y=178).replace(f'y="{178*PX}"', 'y="1_695_450"'),
                      line() + label(10), line() + group(label(), hidden=True),
                      curve() + label(), stroke(curve(), 0) + label(),
                      line().replace('w="19050"', 'w="invalid"') + label(),
                      line().replace('"line"', '"bentConnector2"') + label(),
                      group(line(), hidden=True) + label(),
                      line().replace('rot="0"', 'rot="123"') + label()):
            with self.subTest(key=nodes[:44]):
                report = self.report(nodes)
                summary = report["ooxml_stats"][KEY]
                self.assertEqual((summary["status"], summary["checked_pairs"]), ("unverified", 0))
                self.assertIn(UNKNOWN, [b["code"] for b in report["blockers"]])
                self.assertEqual(report["exit_code"], 2)
        report = self.report(line() + label() + label(4, rot=1))
        summary = report["ooxml_stats"][KEY]
        self.assertEqual(summary["status"], "failed")
        self.assertEqual((summary["unverified"], summary["frame_contacts"]), (1, 1))
        self.assertEqual([b["code"] for b in report["blockers"]], [CROSS, UNKNOWN])

    def test_conflicting_frame_evidence_is_not_resolved_by_first_match(self):
        far = label(y=166)
        for issue, node in (
            ("ambiguous_frame_transform", far.replace("</a:xfrm>", "</a:xfrm><a:xfrm/>")),
            ("ambiguous_frame_transform", far.replace("</a:xfrm>", '<a:off x="1250000" y="911000"/></a:xfrm>')),
            ("ambiguous_text_body", far.replace("<p:txBody>", "<p:txBody/><p:txBody>")),
            ("ambiguous_visibility", far.replace('hidden="0"', 'hidden="maybe"')),
            ("ambiguous_frame_transform", group(far).replace("</a:xfrm>", "</a:xfrm><a:xfrm/>", 1)),
        ):
            with self.subTest(issue=issue):
                nodes = line() + node + label(4, y=194)
                report = self.report(nodes)
                self.assertEqual(report["exit_code"], 2)
                self.assertIn(issue, report["blockers"][-1]["actual"]["reason"])
                root = ET.fromstring(slide(nodes))
                regular, _ = drawing_layers(root, set())
                self.assertNotIn(issue, regular["unsupported"])
                self.assertIn("occlusions", regular)
                strict, _ = drawing_layers(root, set(), strict_frames=True)
                self.assertNotIn("occlusions", strict)

    def test_no_pptx_untrusted_order_and_stale_slide(self):
        self.assertEqual(run_doctor(route_text_clearance=6)["ooxml_stats"][KEY]["reason"], "missing_pptx")
        with ZipFile(self.path, "w") as zf:
            zf.writestr("ppt/slides/slide1.xml", slide(line() + label()))
        report = run_doctor(pptx_path=self.path, route_text_clearance=6)
        self.assertEqual(report["ooxml_stats"][KEY]["reason"], "no_verified_presentation_order")
        package(self.path, {4: slide(line() + label(y=130))})
        facts = inspect_pptx_facts(self.path)
        facts["pages"][0]["slide_sha256"] = "f"*64
        with patch("pptx_facts.inspect_pptx_facts", return_value=facts):
            report = run_doctor(pptx_path=self.path, route_text_clearance=6)
            self.assertEqual(report["ooxml_stats"][KEY]["reason"], "missing_or_changed_slide")
            self.assertEqual(report["exit_code"], 2)

    def test_exhaustion_remains_distinct_from_contact(self):
        segment = ((0, 0), (1, 0), (2, 0), (3, 0))
        slit = (1, 0, 1, 0)  # contact at t=1/3, not a dyadic subdivision endpoint
        self.assertIsNone(box_contact(segment, slit))
        self.assertTrue(hits_box(segment, slit))
        self.assertTrue(box_contact(segment, (1, 0, 2, 1)))
        self.assertFalse(box_contact(segment, (1, 1, 2, 2)))
        with patch("presentation_route_text.box_contact", return_value=None):
            report = self.report(line() + label())
            self.assertEqual(report["blockers"][0]["actual"]["reason"], "intersection_budget_exhausted")
            self.assertEqual(report["ooxml_stats"][KEY]["frame_contacts"], 0)
        for limit in ("_MAX_CONNECTORS", "_MAX_PAIRS"):
            with self.subTest(limit=limit), patch("presentation_route_text."+limit, 1):
                check = self.report(line() + line(key=21) + label(y=123))["ooxml_stats"][KEY]
                self.assertEqual((check["status"], check["reason"]), ("unverified", "inspection_budget_exhausted"))
                self.assertEqual(check["checked_pairs"], 1)

    def test_opt_in_cli_and_finite_values(self):
        package(self.path, {7: slide(label() + line())})
        original = sha256(self.path.read_bytes()).hexdigest()
        normal = run_doctor(pptx_path=self.path)
        self.assertNotIn(KEY, normal["ooxml_stats"])
        self.assertEqual(normal["exit_code"], 0)
        for invalid in (False, True, "0", -1, float("nan"), float("inf")):
            raw: Any = invalid
            with self.subTest(invalid=raw), self.assertRaises(ValueError):
                run_doctor(pptx_path=self.path, route_text_clearance=raw)
        command = [sys.executable, "-I", "-B", "-X", "utf8", str(HTR/"report_engine.py"),
                   "doctor", "--pptx", self.path.name, "--route-text-clearance", "0"]
        process = subprocess.run(command, cwd=self.path.parent, capture_output=True)
        self.assertEqual(process.returncode, 2, process.stderr)
        self.assertEqual(json.loads(process.stdout)["ooxml_stats"][KEY]["frame_contacts"], 1)
        self.assertEqual(sha256(self.path.read_bytes()).hexdigest(), original)
