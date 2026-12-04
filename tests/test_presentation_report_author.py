import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SAMPLE = PROJECT / "examples/bd-logic-views"
sys.path.insert(0, str(PROJECT / "skill-src/how-to-report/scripts"))
from report_engine import execute, parser
from test_presentation_architecture_integration import RAW, asset


def cli(*args):
    return execute(parser().parse_args(list(map(str, args))))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class ReportAuthorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(SAMPLE / "run", self.root / "run")
        shutil.copyfile(SAMPLE / "argument.json", self.root / "selection.json")
        self.draft = self.root / "draft.json"
        self.author = self.root / "output" / "author.json"
        (self.root / "note.txt").write_bytes(b"independent evidence")
        self.local = {"id": "memo", "revision": 2, "binding": {"kind": "local", "ref": "note.txt",
                      "sha256": hashlib.sha256(b"independent evidence").hexdigest()}}
        self.use = {"source_ref": {"id": "logic-run", "revision": 1}, "target_ref": {"id": "proposal", "revision": 1}}
        self.evidence = {"source_ref": self.use["source_ref"], "target_ref": {"id": "service-sheet", "revision": 1},
                         "locator": "供应方估算"}
        self.claim = {"node_id": "request", "claim_kind": "recommendation", "wording": "adapted",
                      "semantic_ref": self.use, "evidence_refs": [self.evidence]}
        self.page = {"id": "decision", "kind": "layout", "layout_version": "0.1", "job": "决定年度服务申请",
                     "notes": "年度基础服务单独审议。",
                     "design_brief": {"version": "0.1", "audience_move": "决定年度服务申请", "messages": [self.claim]},
                     "layout": {"id": "col", "type": "column", "children": [{"id": "request", "type": "leaf",
                     "element": {"type": "text", "role": "title", "runs": [
                         {"text": "基础运维", "weight": 700}, {"text": "72万元", "color": "secondary"}]}}]}}
        self.doc = {"schema_version": "0.1", "project_id": "review", "revision": 1,
                    "brief": {"audience": "评审组"}, "facts": {}, "sources": [self.local], "pages": [self.page]}

    def compose(self):
        write(self.draft, self.doc)
        return cli("report-author", "--run", self.root / "run", "--model", self.root / "selection.json",
                   "--input", self.draft, "--output", self.author)

    def test_free_composition_survives_binding_move_build_and_source_updates(self):
        image = asset()
        (self.root / image["path"]).write_bytes(RAW)
        self.doc["assets"] = {"visual": {"version": "0.1", "items": [image]}}
        self.page["layout"]["children"].append({"id": "drawing", "type": "leaf", "width": 96, "height": 96,
                                               "element": {"type": "image", "asset_ref": image["id"], "fit": "contain"}})
        result = self.compose()
        self.assertEqual("audience_report", result["artifact_purpose"])
        author = json.loads(self.author.read_bytes())
        self.assertEqual([self.page], author["pages"])
        self.assertEqual((self.root / "note.txt").resolve(), Path(author["sources"][0]["binding"]["ref"]))
        self.assertEqual("service-argument", author["brief"]["discovery_handoff"]["models"][0]["model_id"])
        args = result["build_command"]
        self.assertEqual(self.draft.parent.resolve(), Path(args[args.index("--assets")+1]))
        built = cli(*args[args.index("--template"):])
        self.assertEqual("audience_report", built["artifact_purpose"])
        self.assertEqual("audience_report", json.loads(Path(built["receipt_ref"]).read_bytes())["artifact_purpose"])
        with ZipFile(built["pptx"]) as pptx:
            tree = ET.fromstring(pptx.read("ppt/slides/slide1.xml"))
            self.assertEqual([], tree.findall(".//{*}cxnSp"))
            self.assertEqual(1, len(tree.findall(".//{*}pic")))
            self.assertIn("72万元", [n.text for n in tree.findall(".//{*}t")])
        # Frozen source bytes are checked again by the ordinary compiler.
        with (self.root / "run/service.md").open("ab") as out:
            out.write(b"amendment")
        with self.assertRaisesRegex(ValueError, "SHA|changed|mismatch"):
            cli("build", "--input", self.author, "--output", self.root / "changed")
        self.assertFalse((self.root / "changed").exists())

    def test_absent_binding_wrong_model_unregistered_locator_and_source_collision(self):
        self.claim.pop("semantic_ref")
        self.claim.pop("wording")
        self.claim.pop("evidence_refs")
        with self.assertRaisesRegex(ValueError, "page message citing"):
            self.compose()
        self.claim.update(wording="adapted", semantic_ref=self.use)
        self.use["target_ref"]["id"] = "intake"
        with self.assertRaisesRegex(ValueError, "outside"):
            self.compose()
        self.use["target_ref"]["id"] = "proposal"
        self.claim["evidence_refs"] = [self.evidence]
        self.evidence["locator"] = "invented section"
        with self.assertRaisesRegex(ValueError, "unregistered locator"):
            self.compose()
        self.local["id"] = "logic-run"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.compose()
        self.assertFalse(self.author.exists())

    def test_build_rechecks_selected_evidence_after_author_edits(self):
        self.compose()
        author = json.loads(self.author.read_bytes())
        page = author["pages"][0]
        page["layout"]["children"][0]["element"]["runs"][0]["text"] = "年度基础运维申请"
        evidence = page["design_brief"]["messages"][0]["evidence_refs"][0]
        evidence["locator"] = "现行服务"
        write(self.author, author)
        accepted = self.root / "accepted.pptx"
        cli("build", "--for-audience", "--input", self.author, "--output", self.root / "accepted",
            "--pptx", accepted)
        self.assertTrue(accepted.is_file())

        for location in ("invented section", "受理记录"):
            # The second section exists in the Run but belongs to a different model.
            with self.subTest(location=location):
                evidence["locator"] = location
                write(self.author, author)
                rejected = self.root / "rejected.pptx"
                with self.assertRaises(ValueError):
                    cli("build", "--for-audience", "--input", self.author, "--output", self.root / "rejected",
                        "--pptx", rejected)
                self.assertFalse(rejected.exists())
                self.assertFalse((self.root / "rejected").exists())

    def test_review_purpose_cannot_be_relabelled_as_report(self):
        # Old projection authors only carried the logic lineage.
        self.doc["brief"]["logic_edition"] = {"schema": "htr-logic-lineage/1"}
        with self.assertRaisesRegex(ValueError, "analysis diagrams"):
            self.compose()
        self.doc["brief"]["artifact_purpose"] = "audience_report"
        with self.assertRaisesRegex(ValueError, "analysis diagrams"):
            self.compose()
        # Verify compatibility of the old build and the explicit audience guard.
        del self.doc["brief"]["artifact_purpose"]
        self.page.pop("design_brief")
        write(self.draft, self.doc)
        with self.assertRaisesRegex(ValueError, "logic review"):
            cli("build", "--for-audience", "--input", self.draft, "--output", self.root / "rejected")
        res = cli("build", "--input", self.draft, "--output", self.root / "review")
        self.assertEqual("logic_review", res["artifact_purpose"])
        self.assertFalse((self.root / "rejected").exists())

    def test_regular_report_accepts_a_graph_without_discovery_or_special_markers(self):
        self.page.pop("design_brief")
        self.page["layout"]["children"].append({"id": "steps", "type": "leaf", "height": 250,
            "element": {"type": "component", "component": "topology", "layout": "layered",
                        "nodes": [{"id": "intake", "label": "登记申请"}, {"id": "decision", "label": "审议"}],
                        "edges": [{"id": "next", "from": "intake", "to": "decision", "arrow": True}]}})
        write(self.draft, self.doc)
        pptx = self.root / "for-board.pptx"
        result = cli("build", "--for-audience", "--input", self.draft, "--output", self.root / "regular", "--pptx", pptx)
        self.assertEqual("audience_report", result["artifact_purpose"])
        with ZipFile(pptx) as z:
            actual = ET.fromstring(z.read("ppt/slides/slide1.xml"))
            self.assertEqual(1, len(actual.findall(".//{*}cxnSp")))
