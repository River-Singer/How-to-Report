"""The normal BD-to-computed-author entry must preserve the material graph and its evidence."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
FIXTURE = PROJECT / "examples/bd-logic-views"
sys.path.insert(0, str(PROJECT / "skill-src/how-to-report/scripts"))
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
from report_engine import parser, execute
from discovery_logic import project_logic
from discovery_state import Snapshot
from presentation_palette import describe_palette
from report_ppt import DEFAULT_TEMPLATE


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class LogicAuthorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.run = self.root / "run"
        shutil.copytree(FIXTURE / "run", self.run)
        self.selector = self.root / "model.json"
        self.spec = json.loads((FIXTURE / "argument.json").read_bytes())
        write(self.selector, self.spec)
        self.edition = self.root / "edition.json"
        self.author = self.root / "author.json"
        self.page = {"model_id": self.spec["model_id"], "model_revision": 1, "depth": "evidence",
                     "title": "72万元有清单依据，2万元属于条件估算", "claim_ref": "proposal@1"}

    def compose(self, template=None):
        write(self.edition, {"schema": "htr-logic-edition/1", "project_id": "decision", "audience": "预算评审组",
                             "pages": [self.page], "source_names": {"service-sheet@1": "预算资料"}})
        prefix = ["--template", str(template)] if template is not None else []
        return execute(parser().parse_args([*prefix, "logic-author", "--run", str(self.run), "--model", str(self.selector),
                                            "--edition", str(self.edition), "--output", str(self.author)]))

    def inventory(self):
        return {p.relative_to(self.run): p.read_bytes() for p in self.run.rglob("*") if p.is_file()}

    def test_native_fork_join_and_different_sections_from_one_source(self):
        unchanged = self.inventory()
        self.assertEqual(self.compose()["page_count"], 1)
        doc = json.loads(self.author.read_bytes())
        record = doc["brief"]["logic_edition"]["pages"][0]
        self.assertEqual({(e["from_ref"], e["to_ref"], e["relation"]) for e in record["connectors"]},
                         {("base@1", "budget-argument@1", "premise_all"),
                          ("estimate@1", "budget-argument@1", "premise_all"),
                          ("budget-argument@1", "proposal@1", "conclusion")})
        self.assertEqual(len({e["legend_id"] for e in record["connectors"]}), 2)
        build, pptx = self.root / "built", self.root / "budget.pptx"
        execute(parser().parse_args(["build", "--geometry-policy", "computed", "--input", str(self.author),
                                     "--output", str(build), "--pptx", str(pptx)]))
        diag = json.loads((build / "content-diagnostics.json").read_bytes())["pages"][0]["message_contract"]
        citations = [m for m in diag["messages"] if "-citation-" in m["node_id"]]
        bindings = {m["evidence"][0]["locator"]: m for m in citations}
        for locator, owner in (("现行服务", "base"), ("供应方估算", "estimate"), ("待核条款", "scope-open")):
            m = bindings[locator]
            self.assertIn(locator, m["text"])
            self.assertEqual(m["evidence"][0]["target_ref"], {"id": "service-sheet", "revision": 1})
            self.assertIn({"id": owner, "revision": 1}, [anchor["target_ref"] for anchor in m["evidence"][1:]])
        with ZipFile(pptx) as package:
            slide = ET.fromstring(package.read("ppt/slides/slide1.xml"))
        shapes = {s.find("./{*}nvSpPr/{*}cNvPr").get("name"): s for s in slide.findall(".//{*}sp")}
        palette = describe_palette("classic")
        roles = palette["roles"]
        samples = {"logic-01-diagram--node--n1--shape": roles["accentSurface"],
                   "logic-01-diagram--node--n4--shape": roles["secondary"],
                   "logic-01-conditions--surface": palette["styles"]["diagram"]["weak_band_fill"]}
        for shape_name, color in samples.items():
            paint = shapes[shape_name].find("./{*}spPr/{*}solidFill/*")
            actual = palette["theme_slots"][paint.get("val")] if paint.tag.endswith("}schemeClr") else "#" + paint.get("val")
            self.assertEqual(actual, color)
        conclusion_ink = shapes["logic-01-diagram--node--n4--label"].find(".//{*}rPr/{*}solidFill/{*}srgbClr")
        self.assertEqual(conclusion_ink.get("val"), roles["surface"][1:])
        self.assertEqual(len(slide.findall(".//{*}cxnSp")), 3)
        native = "".join(item.text or "" for item in slide.findall(".//{*}t"))
        for label in ("共同前提", "据此提出", "现行服务", "供应方估算", "待核条款", "新主体能否复用既有授权仍待核"):
            self.assertIn(label, native)
        self.assertIn("预算资料", native)
        self.assertNotIn("@1", native)
        self.assertNotIn("service.md", native)
        self.assertEqual(self.inventory(), unchanged)

    def test_omissions_remain_traceable_without_bridging_hidden_nodes(self):
        self.page["depth"] = "executive"
        self.compose()
        doc = json.loads(self.author.read_bytes())
        record = doc["brief"]["logic_edition"]["pages"][0]
        self.assertEqual(record["omitted_refs"], ["base@1", "estimate@1"])
        self.assertEqual(len(record["connectors"]), 1)
        shown = json.dumps(doc["pages"][0]["layout"], ensure_ascii=False)
        self.assertNotIn("@1", shown)
        self.assertIn("适用限定", shown)
        self.assertIn("成立条件", shown)

    def test_width_budget_uses_alternate_template_canvas(self):
        self.spec = json.loads((FIXTURE / "process.json").read_bytes())
        write(self.selector, self.spec)
        self.page.update(model_id=self.spec["model_id"], claim_ref="authorize@1", depth="analytical")
        template = self.root / "wider"
        shutil.copytree(DEFAULT_TEMPLATE, template)
        token_file = template / "templates/tokens.json"
        tokens = json.loads(token_file.read_bytes())
        schema_file = template / "templates/tokens.schema.json"
        schema = json.loads(schema_file.read_bytes())
        for axis, size in (("width", 1536), ("height", 864)):
            tokens["canvas"][axis] = size
            schema["properties"]["canvas"]["properties"][axis]["const"] = size
        write(token_file, tokens)
        write(schema_file, schema)
        self.compose(template)
        doc = json.loads(self.author.read_bytes())
        layout = doc["pages"][0]["layout"]
        graph = next(c["element"] for c in layout["children"] if c.get("element", {}).get("component") == "topology")
        slots = len(graph["nodes"])
        span = tokens["canvas"]["width"] - layout["padding"][0] - layout["padding"][2] - 2*graph["padding"]
        self.assertEqual(graph["node_width"], (span - (slots-1)*graph["layer_gap"]) // slots)
        self.assertEqual({n["fill"] for n in graph["nodes"]}, {"accentSurface"})

    def test_alternative_is_undirected_but_dependency_keeps_its_arrow(self):
        self.spec = json.loads((FIXTURE / "decision.json").read_bytes())
        write(self.selector, self.spec)
        self.page.update(model_id=self.spec["model_id"], claim_ref="extra@1", depth="analytical")
        self.compose()
        doc = json.loads(self.author.read_bytes())
        records = doc["brief"]["logic_edition"]["pages"][0]["connectors"]
        marks = [(e["from_ref"], e["to_ref"], e["arrow"]) for e in records]
        self.assertEqual(marks, [("within@1", "extra@1", False), ("extra@1", "authorize@1", True)])
        texts = [n["element"]["text"] for n in doc["pages"][0]["layout"]["children"]
                 if n.get("element", {}).get("type") == "text"]
        self.assertTrue(any("1 — 2" in text for text in texts))
        self.assertTrue(any("2 → 3" in text for text in texts))

    def test_hidden_relation_condition_stays_with_its_option(self):
        self.spec = json.loads((FIXTURE / "decision.json").read_bytes())
        write(self.selector, self.spec)
        self.page.update(model_id=self.spec["model_id"], claim_ref="within@1", depth="executive")
        self.compose()
        doc = json.loads(self.author.read_bytes())
        page = doc["pages"][0]
        messages = page["design_brief"]["messages"]
        condition = next(m for m in messages if m.get("semantic_ref", {}).get("target_ref", {}).get("id") == "authorize")
        self.assertEqual(condition["evidence_refs"][0]["target_ref"]["id"], "extra-needs-authority")
        pending = [page["layout"]]
        while pending:
            obj = pending.pop()
            if obj["id"] == condition["node_id"]:
                self.assertIn("单独采购合同外改造", obj["element"]["text"])
                self.assertIn("实施前取得变更授权", obj["element"]["text"])
                break
            pending.extend(obj.get("children", []))
        else:
            self.fail("the qualified condition must be a visible text leaf")

    def test_exact_version_or_changed_selector_rejected_before_publish(self):
        for field, value in (("model_revision", 2), ("model_revision", True), ("selector_sha256", "a"*64),
                             ("claim_ref", "proposal@7"), ("layout", "sankey")):
            original = deepcopy(self.page)
            with self.subTest(field=field, value=value):
                self.page[field] = value
                with self.assertRaises(ValueError):
                    self.compose()
                self.assertFalse(self.author.exists())
            self.page = original
        (self.run / "service.md").write_bytes((self.run / "service.md").read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "baseline|content_hash"):
            self.compose()
        self.assertFalse(self.author.exists())

    def test_untrusted_view_and_run_output_rejected_without_writes(self):
        unchanged = self.inventory()
        projection = project_logic(Snapshot(self.run), self.spec)
        write(self.selector, projection)
        with self.assertRaisesRegex(ValueError, "selection"):
            self.compose()
        self.author = self.run / "author.json"
        with self.assertRaisesRegex(ValueError, "outside the Run"):
            self.compose()
        self.assertEqual(self.inventory(), unchanged)

    def test_capacity_failure_retains_graph_and_publishes_nothing(self):
        self.page["graph_height"] = 2
        with self.assertRaisesRegex(ValueError, "topology area|capacity|frame"):
            self.compose()
        self.assertFalse(self.author.exists())


if __name__ == "__main__":
    unittest.main()

