"""A connected node carries its own editable text. Desktop dragging is a separate check."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
SCRIPTS = SOURCE / "how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(SOURCE / "shared/scripts")]

from presentation_document import resolve_text, resolve_value
from presentation_message_contract import observe_message_page, resolve_message_contract
from presentation_page_trace import _native_wording, trace_page_sources
from presentation_sources import run_identity
from presentation_svg import SceneRenderer
from presentation_topology import lower_topology
from report_ppt import TemplateInputError, load_template


DETAIL = "\nMultiple words wrap automatically"
FACTS = {"series": "A"}


def author():
    graph = {"type": "component", "component": "topology", "layout": "layered", "direction": "right",
             "node_width": 222, "node_height": 160, "node_padding": 12, "layer_gap": 148, "routing": {},
             "style": {"font_size": 18, "weight": 700, "insets": [1, 2, 3, 4], "fill": "#EDECEC",
                       "stroke": "#17293B", "color": "#27384A"},
             "nodes": [{"id": "a", "shape": "rect", "label": ["Series ", {"ref": "series"}, DETAIL],
                        "style": {"vertical_anchor": "top", "align": "left"}},
                       {"id": "b", "shape": "roundRect", "label": "明细复核"},
                       {"id": "c", "shape": "ellipse", "label": "明细复核",
                        "style": {"vertical_anchor": "bottom", "align": "right"}}],
             "edges": [{"id": "ab", "from": "a", "to": "b"}, {"id": "bc", "from": "b", "to": "c"}]}
    messages = [{"node_id": f"graph--node--{n}--label", "claim_kind": "fact"} for n in "abc"]
    page = {"id": "process", "kind": "layout", "layout_version": "0.1",
            "layout": {"type": "leaf", "id": "graph", "element": graph},
            "design_brief": {"version": "0.1", "audience_move": "Identify the sequence", "messages": messages}}
    return {"schema_version": "0.1", "project_id": "node-drag", "revision": 1, "brief": {},
            "facts": {"series": {"value": "A"}}, "pages": [page]}


class NativeNodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokens = load_template()[2]

    def lower(self, element):
        return lower_topology({"frame": [40, 40, 1200, 640], "id": "graph", **element},
                              FACTS, [1280, 720], self.tokens)

    def render(self, group):
        scene = {"id": "process", "elements": [group]}
        svg, mapping, _ = SceneRenderer(scene, self.tokens, None, resolve_text, resolve_value, FACTS).render()
        return scene, svg, mapping

    def test_only_native_routing_combines_nodes_including_singletons(self):
        graph = author()["pages"][0]["layout"]["element"]
        graph.update(layout="tree", edges=[], nodes=graph["nodes"][1:2])
        for config in (None, {"mode": "precise"}, {}, {"mode": "native"}):
            with self.subTest(config=config):
                if config is None:
                    graph.pop("routing")
                else:
                    graph["routing"] = config
                group = self.lower(graph)
                original = copy.deepcopy(group)
                _, svg, mapping = self.render(group)
                self.assertEqual(group, original)
                shape, label, _ = mapping
                self.assertEqual((shape["source_shape_id"], label["source_shape_id"]), (101, 102))
                parent, = ET.fromstring(svg).findall(".//*[@id='graph']")
                if config is None or config.get("mode") == "precise":
                    self.assertNotIn("native_text_owner", label)
                    self.assertEqual([child.tag.split("}")[-1] for child in parent], ["rect", "text"])
                    continue
                self.assertEqual(label["native_text_owner"], {"svg_id": shape["svg_id"], "source_shape_id": 101})
                owner, = parent
                self.assertEqual(owner.get("data-pptx-semantic-object"), "shape")
                geometry, text = owner
                self.assertEqual(geometry.get("data-pptx-part"), "geometry")
                self.assertIsNone(geometry.get("id"))
                self.assertEqual(text.get("id"), label["svg_id"])
                self.assertEqual("".join(text.itertext()), "明细复核")

    def test_reject_changed_pair_or_unmeasured_frame(self):
        original = self.lower(author()["pages"][0]["layout"]["element"])
        for change in ("missing", "wrong-label", "reordered", "wrong-frame", "wrong-preset"):
            group = copy.deepcopy(original)
            children = group["children"]
            routing = group["metadata"]["topology_report"]["routing"]
            if change == "missing":
                routing["native_nodes"].pop()
            elif change == "wrong-label":
                routing["native_nodes"][1]["label_id"] = children[-1]["id"]
            elif change == "reordered":
                children[-3], children[-1] = children[-1], children[-3]
                routing["paint_order"] = [child["id"] for child in children]
            elif change == "wrong-frame":
                children[-1]["frame"][0] += 1
            else:
                children[-2]["shape"] = "rect"
            with self.subTest(change=change), self.assertRaisesRegex(TemplateInputError, "native topology"):
                self.render(group)

    def test_message_must_match_actual_svg_owner_even_with_duplicate_text(self):
        doc = author()
        page = doc["pages"][0]
        scene, svg, mapping = self.render(self.lower(page["layout"]["element"]))
        contract = resolve_message_contract(doc, SimpleNamespace(bindings=[]), FACTS)
        observe_message_page(page, contract, scene, mapping, svg, {})
        labels = [m for m in mapping if m["kind"] == "text"]
        labels[1]["native_text_owner"] = labels[2]["native_text_owner"]
        with self.assertRaisesRegex(ValueError, "native text owner mismatch"):
            observe_message_page(page, contract, scene, mapping, svg, {})
        del labels[1]["native_text_owner"]
        with self.assertRaisesRegex(ValueError, "native text owner mismatch"):
            observe_message_page(page, contract, scene, mapping, svg, {})

    def test_computed_export_keeps_one_text_shape_per_node_and_exact_run_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = author()
            refs = [{"id": "entry", "revision": 1}, {"id": "review", "revision": 1}]
            (root / "run.json").write_text(json.dumps({"contract_version": "0.1", "run_id": "sequence",
                "mode": "create", "work_status": "in_progress", "semantic_ref": "semantic.json",
                "artifacts": [], "sources": [], "checks": []}), encoding="utf-8")
            (root / "semantic.json").write_text(json.dumps({"contract_version": "0.1", "run_id": "sequence",
                "nodes": [{**refs[0], "kind": "fact", "text": "Series A" + DETAIL},
                          {**refs[1], "kind": "fact", "text": "明细复核"}]}), encoding="utf-8")
            identity, _ = run_identity(root / "run.json", refs, "frozen")
            source = {"id": "sequence-source", "revision": 1}
            doc["sources"] = [{**source, "binding": {"kind": "run", "run_id": "sequence", "ref": "run.json",
                               "selection": "frozen", "refs": refs, "sha256": identity["sha256"]}}]
            for msg, target in zip(doc["pages"][0]["design_brief"]["messages"], [*refs, refs[1]]):
                msg.update(wording="verbatim", semantic_ref={"source_ref": source, "target_ref": target})
            (root / "author.json").write_text(json.dumps(doc), encoding="utf-8")
            deck, build = root / "deck.pptx", root / "build"
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPTS / "report_engine.py"),
                "build", "--input", "author.json", "--output", str(build), "--pptx", str(deck),
                "--geometry-policy", "computed"], cwd=root, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, (result.stderr + result.stdout)[:3000])
            usages = trace_page_sources(deck, build, root, refs, [])["usages"]
            with ZipFile(deck) as archive:
                slide = ET.fromstring(archive.read(usages[0]["part"]))
            group, = slide.findall(".//{*}grpSp")
            self.assertEqual([c.tag.split("}")[-1] for c in group][2:], ["cxnSp", "cxnSp", "sp", "sp", "sp"])
            shapes = group.findall("{*}sp")
            ids = []
            for shape in shapes:
                identity, = shape.findall("{*}nvSpPr/{*}cNvPr")
                ids.append(identity.attrib["id"])
            self.assertEqual([u["pptx_wording"]["native_id"] for u in usages], ids)
            self.assertTrue(all(u["pptx_wording"]["layout_match"] for u in usages))
            self.assertEqual(len(shapes[0].findall("{*}txBody/{*}p")), 2)
            self.assertTrue(shapes[0].findall(".//{*}br"))
            for index, connector in enumerate(group.findall("{*}cxnSp")):
                start, = connector.findall(".//{*}stCxn")
                end, = connector.findall(".//{*}endCxn")
                self.assertEqual(start.attrib, {"id": ids[index], "idx": "3"})
                self.assertEqual(end.attrib, {"id": ids[index+1], "idx": ["1", "2"][index]})
            for i, shape in enumerate(shapes):
                self.check_text_shape(shape, i)
            messages = json.loads((build / "content-diagnostics.json").read_bytes())["pages"][0]["message_contract"]["messages"]
            self.assertEqual(messages[0]["fact_chain"][0]["id"], "series")
            self.assertEqual([m["node_id"] for m in messages], [f"graph--node--{n}--label" for n in "abc"])
            final = json.loads(Path(str(deck) + ".final-binding.json").read_bytes())
            events = final["conversion_trace"][0]["events"]
            label = messages[1]
            owner = label["object"]["native_text_owner"]
            event, = [e for e in events if e.get("id") == owner["svg_id"]]
            for altered in (events + [event], [e for e in events if e != event],
                            [{**e, "shape_id": int(ids[2])} if e == event else e for e in events]):
                trace = _native_wording(deck.read_bytes(), final, altered, usages[1], label)
                self.assertEqual(trace["status"], "native_address_unverified")
            for wrong in (None, {**owner, "source_shape_id": True}, {**owner, "svg_id": []}):
                bad_label = {**label, "object": {**label["object"], "native_text_owner": wrong}}
                trace = _native_wording(deck.read_bytes(), final, events, usages[1], bad_label)
                self.assertEqual(trace["status"], "native_address_unverified")

    def check_text_shape(self, shape, index):
        from pptx_shapes import get_preset_registry
        self.assertEqual(shape.find("{*}nvSpPr/{*}cNvPr").get("name"), f"graph--node--{'abc'[index]}--shape")
        props = shape.find("{*}spPr")
        self.assertEqual(props.find("{*}solidFill/{*}srgbClr").get("val"), "EDECEC")
        self.assertEqual(props.find("{*}ln/{*}solidFill/{*}srgbClr").get("val"), "17293B")
        preset = props.find("{*}prstGeom")
        self.assertEqual(preset.get("prst"), ["rect", "roundRect", "ellipse"][index])
        guides = {g.get("name"): int(g.get("fmla").split()[1]) for g in preset.findall(".//{*}gd")}
        text_box = get_preset_registry().evaluate(preset.get("prst"), 222, 160, adjustments=guides).text_rectangle
        if text_box is None:
            self.fail("native node lost its text rectangle")
        text, = shape.findall("{*}txBody")
        body = text.find("{*}bodyPr")
        self.assertEqual(body.get("anchor"), ["t", "ctr", "b"][index])
        self.assertEqual(text.find("{*}p/{*}pPr").get("algn"), ["l", "ctr", "r"][index])
        self.assertIsNotNone(body.find("{*}noAutofit"))
        run = text.find("{*}p/{*}r/{*}rPr")
        self.assertEqual((run.get("sz"), run.get("b"), run.find("{*}solidFill/{*}srgbClr").get("val")),
                         ("1350", "1", "27384A"))
        intrinsic = [text_box.left, text_box.top, 222-text_box.right, 160-text_box.bottom]
        for offset, (key, inset) in enumerate(zip(("lIns", "tIns", "rIns", "bIns"), intrinsic), 1):
            self.assertAlmostEqual(int(body.get(key))/9525 + inset, max(12, inset) + offset, delta=.00011)


if __name__ == "__main__":
    unittest.main()
