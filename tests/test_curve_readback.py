"""Saved-curve checks through doctor, with slide-local identities and no Office."""
from __future__ import annotations

from fractions import Fraction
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
from pptx_connections import Shape, endpoint
from presentation_curve_readback import native_paths
from presentation_doctor import run_doctor
from test_pptx_audience_gate import group, package, shape, slide

PX = 9525
DETOUR = (20000, -200000, 80000)
BELOW = "DOC_ROUTE_RADIUS_BELOW_LIMIT"
UNKNOWN = "DOC_ROUTE_RADIUS_UNVERIFIED"


def curve(n=3, *, key=10, w=48*PX, h=108*PX, guides=(), rotation=0, refs="", flags=""):
    values = "".join(f'<a:gd name="adj{i}" fmla="val {v}"/>' for i, v in enumerate(guides, 1))
    return (f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{key}" name="arc"/>'
            f'<p:cNvCxnSpPr>{refs}</p:cNvCxnSpPr><p:nvPr/></p:nvCxnSpPr>'
            f'<p:spPr><a:xfrm rot="{rotation*60000}" {flags}>'
            f'<a:off x="{100*PX}" y="{100*PX}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
            f'<a:prstGeom prst="curvedConnector{n}"><a:avLst>{values}</a:avLst></a:prstGeom>'
            '</p:spPr></p:cxnSp>')


def linked(delta):
    # Two attached endpoints. One EMU is inside contact tolerance but affects the bend.
    edge = curve(w=48*PX+delta, refs='<a:stCxn id="7" idx="3"/><a:endCxn id="8" idx="1"/>')
    return (edge + shape(7, box=(80*PX, 90*PX, 20*PX, 20*PX))
            + shape(8, box=(148*PX, 198*PX, 20*PX, 20*PX)))


def scaled(nodes, sx, sy=Fraction(1)):
    drawing = ET.fromstring(slide(group(nodes)))
    container, = drawing.findall(".//{*}grpSp")
    transform, = container.findall("{*}grpSpPr/{*}xfrm")
    transform.set("flipH", "0")
    extent, = transform.findall("{*}ext")
    children, = transform.findall("{*}chExt")
    for key, scale in (("cx", sx), ("cy", sy)):
        extent.set(key, str(scale.numerator))
        children.set(key, str(scale.denominator))
    return ET.tostring(container, encoding="unicode")


class CurveReadbackTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "after.pptx"

    def report(self, xml, limit=8):
        package(self.path, {9: slide(xml)})
        return run_doctor(pptx_path=self.path, run_preflight=False, route_min_radius=limit)

    def test_saving_changes_one_emu_at_a_boundary_without_losing_contact(self):
        for delta, status in ((0, "pass"), (1, "pass"), (-1, "failed")):
            with self.subTest(delta=delta):
                report = self.report(linked(delta))
                result = report["ooxml_stats"]["route_radius"]
                self.assertEqual(result["status"], status)
                row, = result["curves"]
                self.assertTrue(row["both_contact"])
                self.assertEqual(row["bound_ends"], 2)
                self.assertEqual(row["native_id"], "10")
                self.assertNotIn("point_emu_ratio", row["start"])
                expected = .75*(24+delta/PX/2)**2/54
                self.assertAlmostEqual(row["min_radius_px"], expected, places=10)
                self.assertEqual(result["future_movement"], "not_measured")
                self.assertEqual(result["clearance"], "not_measured")
                self.assertEqual([x["code"] for x in report["blockers"]], [BELOW] if delta < 0 else [])

    def test_ordered_parts_same_native_id_and_hidden_layers(self):
        bad = curve(w=12*PX)
        hidden = bad.replace('id="10"', 'id="19" hidden="1"')
        package(self.path, {9: slide(curve() + hidden + group(curve(key=83, w=PX), hidden=True)),
                            4: slide(bad), 8: slide(bad, show=False)}, order=[8, 9, 4])
        report = run_doctor(pptx_path=self.path, route_min_radius=8)
        summary = report["ooxml_stats"]["route_radius"]
        self.assertEqual((summary["measured"], summary["below_limit"], summary["unverified"]), (2, 1, 0))
        self.assertEqual([r["page_index"] for r in summary["curves"]], [2, 3])
        issue, = report["blockers"]
        self.assertEqual((issue["code"], issue["block_id"], issue["page_id"]), (BELOW, "10", "slide-03"))
        self.assertEqual(issue["actual"]["slide_part"], "ppt/slides/slide4.xml")
        self.assertIn("--route-min-radius 8", issue["verify_cmd"])

    def test_saved_path_is_in_page_space_and_carries_both_original_site_claims(self):
        straight = curve(key=13, rotation=90).replace("curvedConnector3", "straightConnector1")
        bent = curve(key=16).replace("curvedConnector3", "bentConnector3")
        body = slide(linked(0) + straight + bent)
        doc = inspect_pptx_facts(package(self.path, {1: body}))
        (a, curve_path, _), (b, line_path, _), (c, unknown, _) = native_paths(doc["pages"][0], ET.fromstring(body))
        self.assertEqual((a["start"]["target_id"], a["end"]["target_id"]), ("7", "8"))
        self.assertEqual((curve_path[0][0], curve_path[-1][-1]), ((100, 100), (148, 208)))
        self.assertEqual(line_path, [((178, 130), (70, 178))])
        self.assertIsNone(b["min_radius_px"])
        self.assertIsNone(unknown)
        self.assertEqual(c["reason"], "unsupported_preset")
        exact = list(native_paths(doc["pages"][0], ET.fromstring(body), exact=True))
        for row, path, _ in exact[:2]:
            self.assertTrue(all(type(v) is Fraction for part in path for point in part for v in point))
            json.dumps(row, allow_nan=False)
        self.assertEqual([item[1] for item in exact], [curve_path, line_path, None])

    def test_fractional_pixel_radius_equal_to_required_is_accepted_exactly(self):
        # 3 * 106680² = 4 * 112014 * 8 * 9525 in the saved EMU domain.
        for height, status in ((112013, "pass"), (112014, "pass"), (112015, "failed")):
            with self.subTest(height=height):
                report = self.report(curve(2, w=106680, h=height))
                summary = report["ooxml_stats"]["route_radius"]
                self.assertEqual(summary["status"], status)
                if height == 112014:
                    self.assertEqual(summary["min_radius_px"], 8)

    def test_display_ties_do_not_override_exact_radius_or_contact(self):
        # 8 * (1 - 1/n)^2 * (1 + 2/n) is strictly below 8 but rounds to 8.0.
        n = 500_000_000
        nodes = scaled(curve(2, w=24*PX, h=54*PX), Fraction(n-1, n), Fraction(n, n+2))
        result = self.report(nodes)
        issue, = result["blockers"]
        self.assertEqual(issue["code"], BELOW)
        self.assertEqual(issue["actual"]["min_radius_px"], 8)
        self.assertTrue(issue["actual"]["rounded_to_limit"])
        json.dumps(result, allow_nan=False)
        # Exact 20/3 vs the two adjacent user-supplied decimal limits.
        for limit, expected in ((6.666666666666666, "pass"), (6.666666666666667, "failed")):
            check = self.report(curve(2, w=20*PX, h=45*PX), limit)
            self.assertEqual(check["ooxml_stats"]["route_radius"]["status"], expected)
        # Contact is closed at 3 EMU, even when displayed distances coincide.
        m = 10**11
        for shift in (-1, 0, 1):
            check = self.report(scaled(linked(3), Fraction(m+shift, m)))
            row, = check["ooxml_stats"]["route_radius"]["curves"]
            self.assertEqual(row["end"]["gap_emu"], 3)
            self.assertEqual(row["both_contact"], shift <= 0)

    def test_group_scale_one_ninth_preserves_exact_ratio_through_json(self):
        for height, status in ((945133, "pass"), (945134, "pass"), (945135, "failed")):
            with self.subTest(height=height):
                # A non-terminating world coordinate, even though the middle radius is exactly 8 px.
                drawing = ET.fromstring(slide(group(curve(2, w=929640, h=height))))
                transform, = drawing.findall(".//{*}grpSpPr/{*}xfrm")
                children, = transform.findall("{*}chExt")
                extent, = transform.findall("{*}ext")
                for key in ("cx", "cy"):
                    children.set(key, str(9*int(extent.attrib[key])))
                package(self.path, {1: ET.tostring(drawing, encoding="unicode")})
                result = run_doctor(pptx_path=self.path, route_min_radius=8)
                saved = json.loads(json.dumps(result, allow_nan=False))["ooxml_stats"]["route_radius"]
                self.assertEqual(saved["status"], status)
                start = saved["curves"][0]["start"]
                self.assertEqual(start["point_emu"], [2556388.888889, 401388.888889])
                self.assertEqual([Fraction(x) for x in start["point_emu_ratio"]],
                                 [Fraction(23007500, 9), Fraction(3612500, 9)])
                if height == 945134:
                    self.assertEqual(saved["min_radius_px"], 8)

    def test_extreme_fraction_does_not_escape_the_bounded_reader(self):
        token = Fraction(1, 10**700)
        edge = Shape("9", "arc", None, "curvedConnector3", points=((token, token), (1, 1)))
        data = endpoint(edge, 0, None, None, None, "unbound")
        self.assertEqual(data["point_emu"], [0.0, 0.0])
        self.assertIsNone(data["point_emu_ratio"])
        json.dumps(data, allow_nan=False)

    def test_native_defaults_quarter_turns_flips_and_signed_handle_overrides(self):
        for n, w, h, guides, expected in (
                (2, 24, 54, (), 8), (3, 48, 108, (), 8),
                (4, 48, 108, (), 2), (5, 200, 40, DETOUR, 20)):
            for deg in (-180, -90, 0, 90, 270):
                with self.subTest(n=n, deg=deg):
                    xml = curve(n, rotation=deg, flags='flipV="1" flipH="true"', guides=guides, w=w*PX, h=h*PX)
                    result = self.report(xml, expected)["ooxml_stats"]["route_radius"]
                    row, = result["curves"]
                    self.assertEqual((result["status"], row["min_radius_px"]), ("pass", expected))
                    self.assertEqual(row["rotation_deg"], deg % 360)
                    self.assertEqual(list(row["adjustments"].values()), list(guides))
                    self.assertFalse(row["both_contact"])
                    self.assertEqual(row["bound_ends"], 0)
        # Nonuniform group scale doubles the horizontal extent and halves the vertical extent.
        xml = group(curve(5, w=200*PX, h=40*PX, guides=DETOUR))
        self.assertEqual(self.report(xml)["ooxml_stats"]["route_radius"]["min_radius_px"], 2.5)

    def test_unknown_guides_or_geometry_cannot_be_masked_by_a_measured_curve(self):
        normal = curve(5, guides=DETOUR)
        for reason, xml in (
            ("duplicate_handle", normal.replace("adj2", "adj1")),
            ("wrong_order", normal.replace("adj2", "adj1").replace("adj1", "adj2", 1)),
            ("foreign_handle", normal.replace("adj3", "adj8")),
            ("unsupported_formula", normal.replace("val 20000", "*/ 2 3 4")),
            ("floating_point", normal.replace("val 20000", "val 19.5")),
            ("outside_range", normal.replace("val 20000", "val 2147483648")),
            ("extra_list", normal.replace("</a:avLst>", "</a:avLst><a:avLst/>")),
            ("partial", curve(4, guides=(23000,))),
            ("zero_height", curve(h=0)),
            ("zero_width", curve(w=0)),
            ("collapsed_handle", curve(guides=(0,))),
            ("collapsed_center", curve(5)),
            ("unsupported_preset", curve(6)),
            ("missing_identity", curve().replace('id="10"', 'id="invalid"')),
            ("arbitrary_angle", curve(rotation=21)),
            ("malformed_group_rotation", group(curve()).replace('flipH="1"', 'flipH="1" rot="0_0"')),
            ("ambiguous_frame", curve().replace("</a:xfrm>", "</a:xfrm><a:xfrm/>")),
            ("missing_transform", curve().replace("a:xfrm", "a:bad")),
            ("missing_site_identity", curve() + shape(10)),
            ("ambiguous_geometry", curve().replace("</p:spPr>", "<a:custGeom/></p:spPr>")),
            ("anisotropic_turn", group(curve(rotation=90))),
        ):
            with self.subTest(reason=reason):
                report = self.report(curve(key=20) + xml)
                check = report["ooxml_stats"]["route_radius"]
                self.assertEqual((check["measured"], check["unverified"], check["below_limit"]), (1, 1, 0))
                self.assertEqual(check["status"], "unverified")
                self.assertEqual(report["exit_code"], 2)
                stops = [i for i in report["blockers"] if i["code"] == UNKNOWN]
                self.assertEqual(len(stops), 1)
                self.assertTrue(stops[0]["actual"]["reason"])
                self.assertIsNone(stops[0]["actual"]["min_radius_px"])

    def test_duplicate_ids_and_mixed_outcomes_preserve_all_occurrences(self):
        report = self.report(curve() + curve() + curve(key=20, h=PX))
        summary = report["ooxml_stats"]["route_radius"]
        self.assertEqual(summary["status"], "failed")
        self.assertEqual([s["status"] for s in summary["curves"]], ["unverified", "unverified", "below_limit"])
        self.assertEqual([b["code"] for b in report["blockers"]], [UNKNOWN, UNKNOWN, BELOW])

    def test_no_curves_untrusted_order_missing_or_changed_artifact_never_pass(self):
        straight = curve().replace("curvedConnector3", "straightConnector1")
        broken = curve().replace("curvedConnector3", "bentConnector3")
        for only in (straight, broken, "", group(curve(), hidden=True)):
            with self.subTest(only=only[:64]):
                result = self.report(only)
                self.assertEqual(result["ooxml_stats"]["route_radius"]["reason"], "no_native_curves")
                self.assertEqual(result["blockers"][-1]["code"], UNKNOWN)
        with ZipFile(self.path, "w") as zf:
            zf.writestr("ppt/slides/slide1.xml", slide(curve()))
        unknown = run_doctor(pptx_path=self.path, route_min_radius=8)
        self.assertEqual(unknown["ooxml_stats"]["route_radius"]["reason"], "no_verified_presentation_order")
        package(self.path, {4: slide(curve())})
        old = inspect_pptx_facts(self.path)
        package(self.path, {4: slide(curve(w=4*PX))})
        with patch("pptx_facts.inspect_pptx_facts", return_value=old):
            changed = run_doctor(pptx_path=self.path, route_min_radius=8)
            self.assertEqual(changed["ooxml_stats"]["route_radius"]["reason"], "missing_or_changed_slide")
        report = run_doctor(route_min_radius=8)
        self.assertEqual(report["ooxml_stats"]["route_radius"]["reason"], "missing_pptx")
        self.assertEqual(report["blockers"][-1]["code"], UNKNOWN)

    def test_no_opt_in_no_implicit_constraint_and_no_input_writes(self):
        package(self.path, {8: slide(linked(-1))})
        before = sha256(self.path.read_bytes()).digest()
        legacy = run_doctor(pptx_path=self.path)
        self.assertNotIn("route_radius", legacy["ooxml_stats"])
        self.assertTrue(legacy["valid"])
        for limit, rc in ((8, 2), (7, 0)):
            cmd = [sys.executable, "-I", "-B", "-X", "utf8", str(HTR/"report_engine.py"), "doctor",
                   "--pptx", self.path.name, "--no-preflight", "--route-min-radius", str(limit)]
            p = subprocess.run(cmd, cwd=self.path.parent, text=True, capture_output=True, encoding="utf-8")
            self.assertEqual(p.returncode, rc, p.stderr)
            actual = json.loads(p.stdout)
            self.assertEqual(actual["ooxml_stats"]["route_radius"]["below_limit"], int(rc == 2))
            self.assertEqual(sha256(self.path.read_bytes()).digest(), before)
        invalid: tuple[Any, ...] = (False, 0, -1, 10**400, float("inf"), float("nan"), "8")
        for limit in invalid:
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "min_radius"):
                run_doctor(pptx_path=self.path, route_min_radius=limit)


if __name__ == "__main__":
    unittest.main()
