"""Author declarations, static endpoint geometry and a real computed round trip."""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import hashlib
from copy import deepcopy
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skill-src/how-to-report"
sys.path[:0] = [str(p.resolve()) for p in (SKILL/"scripts", ROOT/"skill-src/shared/scripts", SKILL/"runtime/ppt-engine/scripts")]

from pptx_connections import inspect_connections
from pptx_facts import inspect_pptx_facts
from presentation_canvas_svg import CanvasSvgError, lower_canvas_svg
from presentation_compiler import build_project
from ppt_runtime import check_project, export_project

NS = "http://schemas.openxmlformats.org"
A = "{" + NS + "/drawingml/2006/main}"
P = "{" + NS + "/presentationml/2006/main}"
A_TAG = 'data-htr-start-node="left" data-htr-start-site="3"'
B_TAG = 'data-htr-end-node="right" data-htr-end-site="1"'
REQUIRED = 'data-htr-require-snap="both"'
LINE = '<line id="transfer" data-htr-connector="true" x1="130" y1="80" x2="300" y2="80" stroke="#0077C8" stroke-width="2" '
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 160">'
       f'{LINE}{A_TAG} {B_TAG}/>'
       '<g id="wrap" data-htr-snap-node="bundle">'
       '<rect id="l" x="10" y="50" width="120" height="60" data-htr-snap-node="left" fill="#333F48"/></g>'
       '<rect id="r" x="300" y="50" width="120" height="60" data-htr-snap-node="right" fill="#0077C8"/></svg>')
NEED = SVG.replace(LINE, LINE + REQUIRED + " ")


def leaf(name, svg):
    return {"id": name, "block": "custom_svg", "role": "diagram", "fallback": "reject", "svg": svg}


def example(groups):
    return {"schema_version": "0.1", "project_id": "snap-probe", "revision": 1,
            "brief": {"audience": "技术验证", "palette_id": "classic"}, "sources": [], "facts": {},
            "pages": [{"id": "transfer", "intent": "architecture", "blocks": groups}]}


def convert(document, path):
    built = path/"built"
    output = path/"native.pptx"
    build_project(document, built, geometry_policy="computed")
    if check_project(built)["status"] != "pass":
        raise ValueError("invalid build")
    export_project(built, output, built/"tokens.json", for_audience=True)
    return output


def collisions():
    used = {}
    for i in range(1001):
        key = f"block-{i}"
        index = int(hashlib.sha256(f"transfer:{key}".encode()).hexdigest()[:4], 16) % 1000
        if index in used:
            return [used[index], key]
        used[index] = key
    raise AssertionError("expected a collision in 1001 entries")


def lower(svg, **options):
    item = {**leaf("thing", svg), **options}
    item.pop("block")
    _, _, receipt = lower_canvas_svg(item, [56, 132, 765, 300], {})
    metrics = receipt["snap_diagnostics"]
    if metrics["any_bound"] != receipt["dynamic_snap_connectors"]:
        raise AssertionError("legacy receipt changed its meaning")
    return metrics


def slide():
    """A group scales and translates children. An external connector binds both leaves."""
    return ET.fromstring(f"""<p:sld xmlns:p="{P[1:-1]}" xmlns:a="{A[1:-1]}">
    <p:cSld><p:spTree>
      <p:cxnSp>
        <p:nvCxnSpPr><p:cNvPr id="11" name="line"/>
          <p:cNvCxnSpPr><a:stCxn id="3" idx="3"/><a:endCxn id="8" idx="1"/></p:cNvCxnSpPr>
        </p:nvCxnSpPr>
        <p:spPr><a:xfrm><a:off x="1100" y="2400"/><a:ext cx="400" cy="0"/></a:xfrm>
          <a:prstGeom prst="line"/>
        </p:spPr>
      </p:cxnSp>
      <p:grpSp>
        <p:nvGrpSpPr><p:cNvPr id="17" name="owner"/></p:nvGrpSpPr>
        <p:grpSpPr><a:xfrm><a:off x="900" y="2000"/><a:ext cx="800" cy="800"/>
          <a:chOff x="70" y="50"/><a:chExt cx="400" cy="400"/></a:xfrm></p:grpSpPr>
        <p:sp><p:nvSpPr><p:cNvPr id="3" name="source"/></p:nvSpPr>
          <p:spPr><a:xfrm><a:off x="70" y="200"/><a:ext cx="100" cy="100"/></a:xfrm>
          <a:prstGeom prst="rect"/></p:spPr></p:sp>
        <p:sp><p:nvSpPr><p:cNvPr id="8" name="sink"/></p:nvSpPr>
          <p:spPr><a:xfrm><a:off x="370" y="200"/><a:ext cx="100" cy="100"/></a:xfrm>
          <a:prstGeom prst="roundRect"/></p:spPr></p:sp>
      </p:grpSp>
    </p:spTree></p:cSld></p:sld>""")


WANT = [{"name": "line", "start": {"name": "source", "site": 3},
         "end": {"native_id": "8", "site": 1}}]


class CanvasChecks(unittest.TestCase):
    def test_forward_references_and_separate_unknown_intent(self):
        baseline = lower(SVG)
        self.assertEqual([baseline[k] for k in ("any_bound", "both_bound", "single_bound", "both_contact")],
                         [1, 1, 0, 1])
        self.assertIsNone(baseline["matched"])
        self.assertIsNone(baseline["requirements_met"])
        self.assertEqual(baseline["post_edit"], "not_measured")
        strict = lower(NEED)
        self.assertEqual(strict["matched"], 1)
        self.assertTrue(strict["requirements_met"])
        self.assertEqual(strict["required"][0]["start"], {"name": "left", "parent": "thing", "site": 3})

    def test_single_and_plain_lines_are_not_errors(self):
        for label, remove, key in (("start", A_TAG, "end"), ("end", B_TAG, "start")):
            with self.subTest(label=label):
                single = lower(SVG.replace(remove, ""))
                self.assertEqual((single["any_bound"], single["single_bound"], single["both_bound"]), (1, 1, 0))
                self.assertEqual(single["connectors"][0][label]["reason"], "unbound")
                self.assertTrue(single["connectors"][0][key]["contact"])
                self.assertIsNone(single["requirements_met"])
        plain = lower(SVG.replace(B_TAG, "").replace(A_TAG, ""))
        self.assertEqual(plain["unbound"], 1)
        self.assertEqual(plain["issues"], [])
        ordinary = lower(SVG.replace('data-htr-connector="true"', ""))
        self.assertEqual(ordinary["total"], 0)

    def test_end_diagnostics_explain_why_and_declaring_both_fails_closed(self):
        for field, value, reason in (
            ('data-htr-end-node="right"', '', "missing_node"),
            ('data-htr-end-site="1"', '', "missing_site"),
            ('end-node="right"', 'end-node="r"', "element_id_not_snap_node"),
            ('end-node="right"', 'end-node="bundle"', "unsupported_group"),
            ('end-node="right"', 'end-node="absent"', "missing_target"),
            ('end-site="1"', 'end-site="0"', "detached"),
            ('end-node="right"', 'end-node="left"', "detached"),
            ('x2="300"', 'x2="296"', "detached"),
        ):
            with self.subTest(reason=reason, value=value):
                row = lower(SVG.replace(field, value))
                self.assertEqual(row["both_contact"], 0)
                self.assertEqual(row["connectors"][0]["end"]["reason"], reason)
                with self.assertRaises(CanvasSvgError) as ctx:
                    lower(NEED.replace(field, value))
                self.assertEqual(ctx.exception.diagnostic["code"], "canvas_svg_required_snap")
                self.assertEqual(ctx.exception.diagnostic["reason"], reason)

    def test_reject_ambiguous_or_invalid_site_and_picture_downgrade(self):
        for old, new in (('snap-node="right"', 'snap-node="left"'),
                         ('snap-node="bundle"', 'snap-node="left"'),
                         (B_TAG, B_TAG + ' data-to-node="left"'),
                         ('end-site="1"', 'end-site="4"'),
                         ('end-site="1"', 'end-site="1.5"'),
                         ('end-site="1"', 'end-site="-1"'),
                         (REQUIRED, 'data-htr-require-snap="left"'),
                         ('data-htr-connector="true"', '')):
            with self.subTest(new=new), self.assertRaises(CanvasSvgError):
                lower(NEED.replace(old, new))
        with self.assertRaisesRegex(CanvasSvgError, "editable native shapes"):
            lower(NEED, render_mode="vector_picture")

    def test_required_connector_in_undrawn_definitions_cannot_hide_behind_valid_one(self):
        with self.assertRaisesRegex(CanvasSvgError, "drawable line"):
            lower(NEED.replace("</svg>", f'<defs>{LINE}{A_TAG} {B_TAG} {REQUIRED}/></defs></svg>'))

    def test_hidden_connector_and_targets_do_not_reappear_after_lowering(self):
        for element, style in (('<line id="transfer"', 'style="display:none"'),
                               ('<rect id="r"', 'visibility="hidden"'),
                               ('<g id="wrap"', 'display="none"'),
                               ('<g id="wrap"', 'opacity="0"')):
            with self.subTest(element=element, style=style), self.assertRaises(CanvasSvgError):
                lower(NEED.replace(element, f"{element} {style}"))
        restored = NEED.replace('<g id="wrap"', '<g id="wrap" visibility="hidden"')
        restored = restored.replace('<rect id="l"', '<rect id="l" style="visibility:visible"')
        self.assertTrue(lower(restored)["requirements_met"])
        single = lower(SVG.replace('<rect id="r"', '<rect id="r" visibility="hidden"'))
        self.assertEqual(single["single_bound"], 1)
        self.assertIsNone(single["connectors"][0]["end"]["contact"])

    def test_scaled_ellipse_and_transformed_path_have_distinct_site_contracts(self):
        circle = NEED.replace('<rect id="r" x="300" y="50" width="120" height="60"',
                              '<circle id="r" cx="330" cy="80" r="30"').replace('end-site="1"', 'end-site="2"')
        self.assertTrue(lower(circle)["requirements_met"])
        rotated = SVG.replace('id="r"', 'id="r" transform="rotate(10 350 80)"')
        end = lower(rotated)["connectors"][0]["end"]
        self.assertEqual(end["reason"], "unsupported_target")
        self.assertIsNone(end["contact"])


class DrawingMLChecks(unittest.TestCase):
    def test_coordinates_use_group_origin_scale_and_horizontal_flip(self):
        doc = slide()
        row = inspect_connections(doc, expected=WANT)
        self.assertEqual(row["matched"], 1)
        edge = row["connectors"][0]
        self.assertEqual(edge["start"]["site_emu"], [1100, 2400])
        self.assertEqual(edge["end"]["site_emu"], [1500, 2400])
        doc.find(f".//{P}grpSpPr/{A}xfrm").set("flipH", "1")
        self.assertFalse(inspect_connections(doc, expected=WANT)["requirements_met"])
        doc.find(f".//{P}cxnSp/{P}spPr/{A}xfrm").set("flipH", "true")
        self.assertTrue(inspect_connections(doc, expected=WANT)["requirements_met"])

    def test_quarter_turn_uses_original_coordinate_center_and_signed_span(self):
        doc = slide()
        props = doc.find(f".//{P}cxnSp/{P}spPr")
        props.find(A+"prstGeom").set("prst", "curvedConnector5")
        xfrm = props.find(A+"xfrm")
        xfrm.set("rot", "5400000")
        xfrm.set("flipV", "1")
        xfrm.find(A+"off").attrib.update(x="1300", y="2200")
        xfrm.find(A+"ext").attrib.update(cx="0", cy="400")
        self.assertTrue(inspect_connections(doc, expected=WANT)["requirements_met"])
        xfrm.set("rot", "2700000")
        actual = inspect_connections(doc, expected=WANT)
        self.assertFalse(actual["requirements_met"])
        self.assertIsNone(actual["connectors"][0]["end"]["contact"])

    def test_tolerance_does_not_replace_reference_or_intent_checks(self):
        for delta in (0, 3, 4):
            doc = slide()
            doc.find(f".//{P}cxnSp/{P}spPr/{A}xfrm/{A}ext").set("cx", str(400+delta))
            out = inspect_connections(doc, expected=WANT)
            end = out["connectors"][0]["end"]
            self.assertEqual(end["gap_emu"], delta)
            self.assertEqual(end["contact"], delta <= 3)
            self.assertEqual(out["requirements_met"], delta <= 3)
        for field, value, intent in (("idx", "0", "wrong_site"), ("id", "3", "wrong_target")):
            doc = slide()
            doc.find(".//" + A + "endCxn").set(field, value)
            out = inspect_connections(doc, expected=WANT)
            end = out["connectors"][0]["end"]
            self.assertEqual(end["intent"], intent)
            self.assertEqual(end["expected_gap_emu"], 0)
            self.assertGreater(end["gap_emu"], 0)
            self.assertEqual(out["matched"], 0)

    def test_duplicate_missing_hidden_unsupported_and_invalid_endpoints(self):
        def check_end(doc, reason, reference=False):
            out = inspect_connections(doc, expected=WANT)
            end = out["connectors"][0]["end"]
            self.assertEqual(end["reason"], reason)
            self.assertIsNone(end["contact"])
            self.assertEqual(end["bound"], reference)
            self.assertFalse(out["requirements_met"])

        for key, val, reason in (("idx", "4", "invalid_site"), ("idx", "-1", "invalid_site"),
                                 ("id", "66", "missing_target"), ("id", "fish", "invalid_target_id"),
                                 ("id", "17", "unsupported_target")):
            doc = slide()
            doc.find(".//" + A + "endCxn").set(key, val)
            check_end(doc, reason, val == "17")
        doc = slide()
        container = doc.find(".//" + P + "cNvCxnSpPr")
        container.append(deepcopy(container.find(A + "endCxn")))
        check_end(doc, "duplicate_reference")
        doc = slide()
        owner = doc.find(".//" + P + "grpSp")
        owner.append(deepcopy(owner.findall(P + "sp")[-1]))
        check_end(doc, "duplicate_target_id")
        doc = slide()
        doc.find(f".//{P}nvGrpSpPr/{P}cNvPr").set("hidden", "1")
        check_end(doc, "hidden_or_unresolved", True)
        doc = slide()
        root_props = ET.Element(P + "nvGrpSpPr")
        ET.SubElement(root_props, P + "cNvPr", id="1", hidden="1")
        doc.find(".//" + P + "spTree").insert(0, root_props)
        check_end(doc, "hidden_or_unresolved", True)
        doc = slide()
        doc.find(f".//{P}grpSpPr/{A}xfrm/{A}chExt").set("cx", "0")
        check_end(doc, "unresolved_transform", True)

    def test_malformed_expected_selectors_and_missing_line(self):
        for spec in ([], WANT*2, [{**WANT[0], "native_id": "11"}],
                     [{**WANT[0], "start": {"name": "source", "site": True}}]):
            with self.assertRaises(ValueError):
                inspect_connections(slide(), expected=spec)
        doc = slide()
        tree = doc.find(".//" + P + "spTree")
        tree.remove(tree.find(P+"cxnSp"))
        out = inspect_connections(doc, expected=WANT)
        self.assertEqual(out["total"], 0)
        self.assertFalse(out["requirements_met"])
        self.assertEqual(out["issues"][0]["reason"], "missing_or_ambiguous_connector")

    def test_two_canvases_with_colliding_preferred_ids_survive_final_rebinding(self):
        ids = collisions()
        with TemporaryDirectory(prefix="htr-snap-") as tmp:
            output = convert(example([leaf(n, NEED) for n in ids]), Path(tmp))
            facts = inspect_pptx_facts(output)
            self.assertEqual(facts["author_binding"], "bound")
            self.assertEqual(facts["blockers"], [])
            obs = facts["pages"][0]["connections"]
            self.assertEqual(obs["matched"], 2)
            self.assertTrue(obs["requirements_met"])
            self.assertEqual([r["parent"] for r in obs["connectors"]], ids)
            with ZipFile(output) as z:
                xml = ET.fromstring(z.read("ppt/slides/slide1.xml"))
            native = [x.get("id") for x in xml.iter(P + "cNvPr")]
            self.assertEqual(len(native), len(set(native)))
            self.assertEqual(len({r[k]["target_id"] for r in obs["connectors"] for k in ("start", "end")}), 4)
            # Losing the binding never turns a static shape into proof of intent.
            self.assertIsNone(inspect_pptx_facts(output, bindings={})["pages"][0]["connections"]["matched"])
            required = deepcopy(obs["required"])
            required[0]["end"]["site"] = 0
            with self.assertRaisesRegex(ValueError, "conflict"):
                inspect_pptx_facts(output, expected={"ppt/slides/slide1.xml": required})
            losing = inspect_pptx_facts(output, bindings={}, expected={"ppt/slides/slide1.xml": required})
            self.assertEqual(losing["blockers"][0]["category"], "connection_requirements_unmet")
            self.assertEqual(losing["pages"][0]["connections"]["matched"], 1)
            self.assertEqual(losing["pages"][0]["connections"]["both_contact"], 2)


if __name__ == "__main__":
    unittest.main()
