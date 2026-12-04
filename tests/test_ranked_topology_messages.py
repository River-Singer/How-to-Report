"""Bind actual ranked labels and verify final DrawingML, including group scope."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
from presentation_document import validate_document
from presentation_page_trace import _native_wording, trace_page_sources
from presentation_sources import run_identity


def ref(identifier):
    return {"id": identifier, "revision": 1}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def author():
    label = "graph--node--first--label"
    return {"schema_version": "0.1", "project_id": "grouped-text", "revision": 1, "brief": {},
            "facts": {"series": {"value": "A"}}, "relations": [{"id": "limit", "type": "qualifies",
            "from": "scope", "to": label}], "pages": [{"id": "process", "kind": "layout", "layout_version": "0.1",
            "layout": {"type": "column", "id": "body", "padding": 40, "children": [
                {"type": "leaf", "id": "scope", "element": {"type": "text", "runs": [
                    {"text": "Series ", "weight": 700}, {"text": "A only.", "color": "#303030"}]}},
                {"type": "leaf", "id": "graph", "height": 460, "element": {"type": "component",
                    "component": "topology", "layout": "layered", "direction": "right", "node_width": 260,
                    "nodes": [{"id": "first", "label": ["Series ", {"ref": "series"}]},
                              {"id": "next", "label": "Examine"}],
                    "edges": [{"id": "go", "from": "first", "to": "next", "arrow": True}]}}]},
            "design_brief": {"version": "0.1", "audience_move": "Understand coverage", "relationship_ids": ["limit"],
                "messages": [{"node_id": label, "claim_kind": "fact", "preserve_node_ids": ["scope"]},
                             {"node_id": "scope", "claim_kind": "fact"}]}}]}


class RankedTopologyMessages(unittest.TestCase):
    def test_unused_generated_name_does_not_reserve_other_document_ids(self):
        doc = author()
        doc["facts"]["graph--node--next--label"] = {"value": 2}
        validate_document(doc)
        graph = doc["pages"][0]["layout"]["children"][1]["element"]
        doc["facts"]["stepname"] = {"value": "next"}
        graph["nodes"][1]["id"] = graph["edges"][0]["to"] = {"ref": "stepname"}
        validate_document(doc)

    def test_unsupported_target_and_collisions(self):
        for target in ("graph--node--first--shape", "graph--edge--go", "graph--node--missing--label"):
            doc = author()
            doc["pages"][0]["design_brief"]["messages"][0]["node_id"] = target
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "unique text leaf"):
                validate_document(doc)
        doc = author()
        label = doc["pages"][0]["design_brief"]["messages"][0]["node_id"]
        doc["pages"][0]["layout"]["children"].append({"id": label, "type": "leaf",
                                                      "element": {"type": "text", "text": "same"}})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_document(doc)
        for variant in ("arrow-ring", "unrecognized"):
            doc = author()
            doc["pages"][0]["layout"]["children"][1]["element"].update(layout="cycle", variant=variant)
            with self.subTest(variant=variant), self.assertRaisesRegex(ValueError, "unique text leaf"):
                validate_document(doc)
        doc = author()
        doc["facts"][label] = {"value": 8}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_document(doc)

    def test_computed_export_and_exact_run_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            claim, scope = ref("observation"), ref("caveat")
            write(root / "run.json", {"contract_version": "0.1", "run_id": "grouped", "mode": "create",
                "work_status": "in_progress", "semantic_ref": "semantic.json", "artifacts": [], "sources": [], "checks": []})
            detail = "\nMore detailed information with long lines to wrap inside this node."
            write(root / "semantic.json", {"contract_version": "0.1", "run_id": "grouped", "nodes": [
                {**claim, "kind": "fact", "text": "Series A" + detail}, {**scope, "kind": "fact", "text": "Series A only."}]})
            identity, _ = run_identity(root / "run.json", [claim, scope], "frozen")
            doc = author()
            doc["pages"][0]["layout"]["children"][1]["element"]["nodes"][0]["label"].append(detail)
            doc["sources"] = [{**ref("run-source"), "binding": {"kind": "run", "run_id": "grouped",
                "ref": "run.json", "selection": "frozen", "refs": [claim, scope], "sha256": identity["sha256"]}}]
            for message, target in zip(doc["pages"][0]["design_brief"]["messages"], (claim, scope)):
                message.update(wording="verbatim", semantic_ref={"source_ref": ref("run-source"), "target_ref": target})
            doc["pages"].append({"id": "return", "kind": "layout", "layout_version": "0.1", "layout": {"id": "loop",
                "type": "leaf", "element": {"type": "component", "component": "topology", "layout": "cycle",
                    "arrow": True, "nodes": [{"id": "a", "label": "Series A only."}, {"id": "b", "label": "Review"},
                                              {"id": "c", "label": "Return"}]}},
                "design_brief": {"version": "0.1", "audience_move": "Identify the limits",
                    "messages": [{"node_id": "loop--node--a--label", "claim_kind": "fact", "wording": "verbatim",
                                  "semantic_ref": {"source_ref": ref("run-source"), "target_ref": scope}}]}})
            write(root / "author.json", doc)
            deck, build = root / "model.pptx", root / "build"
            proc = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPTS / "report_engine.py"), "build",
                "--input", str(root / "author.json"), "--output", str(build), "--pptx", str(deck),
                "--geometry-policy", "computed"], cwd=root, capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            trace = trace_page_sources(deck, build, root, [claim, scope], [])
            self.assertEqual(len(trace["usages"]), 3)
            first, rich, cycle = trace["usages"]
            self.assertTrue(first["pptx_wording"]["layout_match"])
            self.assertEqual(first["pptx_wording"]["status"], "different_text")  # Raw native text includes soft breaks.
            self.assertTrue(rich["pptx_wording"]["layout_match"])
            self.assertEqual(rich["pptx_wording"]["status"], "exact_text")
            self.assertEqual(rich["pptx_wording"]["text_sha256"], rich["text_sha256"])
            self.assertTrue(cycle["pptx_wording"]["layout_match"])
            with ZipFile(deck) as archive:
                slide = ET.fromstring(archive.read(first["part"]))
                loop = ET.fromstring(archive.read(cycle["part"]))
            loop_connectors = loop.findall(".//{*}cxnSp/{*}nvCxnSpPr/{*}cNvCxnSpPr")
            loop_shapes = {obj.get("name"): obj.get("id") for obj in loop.findall(".//{*}grpSp/{*}sp/{*}nvSpPr/{*}cNvPr")}
            self.assertEqual(cycle["pptx_wording"]["native_id"], loop_shapes[cycle["node_id"]])
            self.assertEqual({(obj.find("{*}stCxn").get("id"), obj.find("{*}endCxn").get("id"))
                              for obj in loop_connectors},
                             {(loop_shapes[f"loop--node--{a}--shape"], loop_shapes[f"loop--node--{b}--shape"])
                              for a, b in (("a", "b"), ("b", "c"), ("c", "a"))})
            group = next(g for g in slide.findall(".//{*}grpSp")
                         if g.find("{*}nvGrpSpPr/{*}cNvPr").get("name") == "graph")
            shapes = {obj.get("name"): obj.get("id") for obj in group.findall("{*}sp/{*}nvSpPr/{*}cNvPr")}
            self.assertEqual(first["pptx_wording"]["native_id"], shapes[first["node_id"]])
            connector = group.find("{*}cxnSp/{*}nvCxnSpPr/{*}cNvCxnSpPr")
            self.assertEqual(connector.find("{*}stCxn").get("id"), shapes["graph--node--first--shape"])
            self.assertEqual(connector.find("{*}endCxn").get("id"), shapes["graph--node--next--shape"])
            diagnostic = json.loads((build / "content-diagnostics.json").read_bytes())
            bound = diagnostic["pages"][0]["message_contract"]["messages"][0]
            self.assertEqual(bound["fact_chain"][0]["id"], "series")
            self.assertEqual(bound["preserved"][0]["text"], "Series A only.")
            sidecar = json.loads(Path(str(deck) + ".final-binding.json").read_bytes())
            events = next(t["events"] for t in sidecar["conversion_trace"] if t["slide_num"] == 1)
            # Moving even one measured wrap inside the same hard paragraph
            # invalidates layout_match, even though the logical words agree.
            lengths = bound["rendered_line_lengths"][1]
            lengths[0] += 1
            lengths[1] -= 1
            self.assertFalse(_native_wording(deck.read_bytes(), sidecar, events, first, bound)["layout_match"])


if __name__ == "__main__":
    unittest.main()
