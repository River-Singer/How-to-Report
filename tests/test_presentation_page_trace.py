"""Read all declared usages across a computed deck after further Run revisions."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
from presentation_page_trace import trace_page_sources
from presentation_sources import run_identity


def ref(name, revision=1):
    return {"id": name, "revision": revision}


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def read(path):
    return json.loads(path.read_bytes())


class PageTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name).resolve()
        cls.run_dir = cls.root / "run"
        cls.run_dir.mkdir()
        cls.long_text = "本次观察只覆盖已核实的四批订单。" * 20
        cls.record = {"contract_version": "0.1", "run_id": "trace", "mode": "create", "work_status": "in_progress",
                      "semantic_ref": "semantic.json", "sources": [{**ref("ledger"), "ref": "ledger.txt"},
                                                                   {**ref("context"), "ref": "context.txt"}],
                      "decision_context": {"version": "0.1", "target": ref("context"),
                                           "decision_id": "measurement-context", "reason": "Use original series"},
                      "artifacts": [], "checks": [], "version_state": {"version": "0.1", "acceptances": [],
                      "selections": [{"decision_id": name, "target": ref(name), "reason": "Initial selection"}
                                     for name in ("claim", "ledger", "context")]}}
        (cls.run_dir / "ledger.txt").write_text("Original recorded measurements.", encoding="utf-8")
        (cls.run_dir / "context.txt").write_text("Pilot measurements", encoding="utf-8")
        save(cls.run_dir / "run.json", cls.record)
        wording = ["Unqualified finding", cls.long_text, "Separately considered wording"]
        nodes = [{**ref("claim", n), "kind": "claim", "text": t, "uses": [ref("ledger")]}
                 for n, t in enumerate(wording, 1)]
        nodes[0]["author_metadata"] = {"code": 1}
        save(cls.run_dir / "semantic.json", {"contract_version": "0.1", "run_id": "trace", "nodes": nodes})
        sources, pages = [], []
        for name, targets, mode in (("earlier", [ref("claim")], "current"),
                                    ("revisions", [ref("claim", 2), ref("claim", 3)], "frozen")):
            digest, _ = run_identity(cls.run_dir / "run.json", targets, mode)
            sources.append({**ref(name), "binding": {"kind": "run", "ref": "run.json", "run_id": "trace",
                           "selection": mode, "refs": targets, "sha256": digest["sha256"]}})
        for i, revision in enumerate([1, 2, 1, 3, None], 1):
            node_id = f"message-{i}"
            page = {"id": f"meeting-{i}", "kind": "layout", "layout_version": "0.1", "job": "Explain the finding",
                    "layout": {"type": "leaf", "id": node_id, "element": {"type": "text",
                               "text": wording[revision - 1] if revision else "Unqualified finding"}}}
            if revision:
                source = ref("earlier" if revision == 1 else "revisions")
                page["design_brief"] = {"version": "0.1", "audience_move": "Compare the finding", "messages": [
                    {"node_id": node_id, "claim_kind": "synthesis", "wording": "verbatim",
                     "semantic_ref": {"source_ref": source, "target_ref": ref("claim", revision)},
                     "evidence_refs": [{"source_ref": source, "target_ref": ref("ledger"), "locator": "row 1"}]}]}
            pages.append(page)
        author = {"schema_version": "0.1", "project_id": "page-trace", "revision": 1,
                  "brief": {}, "facts": {}, "pages": pages, "sources": sources}
        author_file = cls.run_dir / "author.json"
        save(author_file, author)
        cls.deck = cls.root / "selected.pptx"
        cls.build = cls.root / "build"
        cmd = [sys.executable, "-B", str(SCRIPTS / "report_engine.py"), "build", "--input", str(author_file),
               "--output", str(cls.build), "--pptx", str(cls.deck), "--geometry-policy", "computed"]
        proc = subprocess.run(cmd, cwd=cls.root, capture_output=True, encoding="utf-8")
        if proc.returncode:
            raise AssertionError(proc.stderr)
        # Old selection decisions and old bytes survive the new selection.
        record = read(cls.run_dir / "run.json")
        record["version_state"]["selections"].append(
            {"decision_id": "correction", "target": ref("claim", 2), "reason": "Scope the finding"})
        save(cls.run_dir / "run.json", record)

    def trace(self, deck=None, run=None, build=None):
        return trace_page_sources(deck or self.deck, build or self.build, run or self.run_dir,
                                  [ref("claim")], [ref("claim", 2)], [ref("ledger")])

    def test_all_exact_revisions_and_full_wording_with_unbound_page(self):
        copied = self.root / "registered-artifact.pptx"
        shutil.copyfile(self.deck, copied)  # Version store has no adjacent sidecar.
        result = self.trace(copied)
        self.assertEqual(result["artifact_sha256"], hashlib.sha256(copied.read_bytes()).hexdigest())
        semantic = [u for u in result["usages"] if u["role"] == "semantic"]
        self.assertEqual([(u["relation"], u["target_ref"]["revision"], u["slide_num"]) for u in semantic],
                         [("original", 1, 1), ("followup", 2, 2), ("original", 1, 3), ("other_revision", 3, 4)])
        self.assertEqual(semantic[1]["text"], self.long_text)
        self.assertEqual(semantic[1]["text_sha256"], hashlib.sha256(self.long_text.encode()).hexdigest())
        self.assertEqual(semantic[0]["pptx_wording"]["status"], "exact_text")
        self.assertEqual(semantic[0]["pptx_wording"]["text"], "Unqualified finding")
        self.assertEqual(semantic[0]["part"], "ppt/slides/slide1.xml")
        evidence = [u for u in result["usages"] if u["role"] == "evidence"]
        self.assertEqual(len(evidence), 4)
        self.assertTrue(all(u["relation"] == "related_evidence" and u["target_ref"] == ref("ledger")
                            and u["locator"] == "row 1" for u in evidence))
        self.assertNotEqual(evidence[0]["closure_sha256"], evidence[1]["closure_sha256"])
        self.assertEqual(result["pages"][-1]["status"], "no_bound_message_contract")
        self.assertEqual(result["pages"][-1]["other_object_ids"], ["message-5"])
        self.assertEqual(result["coverage"]["unbound_content"], "unknown")

    def test_foreign_run_and_same_named_ref_with_different_source_bytes(self):
        other = self.root / "foreign"
        shutil.copytree(self.run_dir, other)
        (other / "ledger.txt").write_text("A different series", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "closure changed"):
            self.trace(run=other)
        for name in ("run.json", "semantic.json"):
            doc = read(other / name)
            doc["run_id"] = "foreign"
            save(other / name, doc)
        with self.assertRaisesRegex(ValueError, "different Run"):
            self.trace(run=other)

    def test_rejects_changed_deck_and_changed_bound_diagnostics(self):
        changed = self.root / "other.pptx"
        changed.write_bytes(self.deck.read_bytes() + b"other deck")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.trace(changed)
        other = self.root / "other-build"
        shutil.copytree(self.build, other)
        diagnostic = other / "content-diagnostics.json"
        diagnostic.write_bytes(diagnostic.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "checked input bytes differ"):
            self.trace(build=other)

    def test_rejects_changed_decision_context_under_identical_source_id_and_revision(self):
        other = self.root / "replaced-context"
        shutil.copytree(self.run_dir, other)
        record = read(other / "run.json")
        record["decision_context"]["reason"] = "Different measurement scope"
        save(other / "run.json", record)
        with self.assertRaisesRegex(ValueError, "decision context changed"):
            self.trace(run=other)

    def test_rejects_retyped_metadata_on_frozen_revision(self):
        other = self.root / "retyped"
        shutil.copytree(self.run_dir, other)
        semantic = read(other / "semantic.json")
        semantic["nodes"][0]["author_metadata"]["code"] = True
        save(other / "semantic.json", semantic)
        with self.assertRaisesRegex(ValueError, "closure changed"):
            self.trace(run=other)

    def test_rejects_asset_that_changed_domain_with_identical_fields(self):
        other = self.root / "reclassified"
        shutil.copytree(self.run_dir, other)
        record = read(other / "run.json")
        record["artifacts"].append(record["sources"].pop(0))
        save(other / "run.json", record)
        with self.assertRaisesRegex(ValueError, "message reference differs"):
            self.trace(run=other)

    def test_historical_export_without_native_address_keeps_authored_wording(self):
        # Earlier sidecars may contain a final roster without a usable conversion
        # trace. The checked bytes and all declared source uses are still intact.
        build = self.root / "historic-build"
        shutil.copytree(self.build, build)
        deck = self.root / "historic.pptx"
        shutil.copyfile(self.deck, deck)
        final = read(Path(str(self.deck) + ".final-binding.json"))
        final["conversion_trace"] = []
        sidecar = Path(str(deck) + ".final-binding.json")
        save(sidecar, final)
        export = build / "validation/ppt-export.json"
        receipt = read(export)
        receipt["final_binding"].update(path=str(sidecar), sha256=hashlib.sha256(sidecar.read_bytes()).hexdigest())
        save(export, receipt)
        result = self.trace(deck, build=build)
        first = result["usages"][0]
        self.assertEqual(first["text"], "Unqualified finding")
        self.assertEqual(first["pptx_wording"], {"status": "native_address_unverified"})


if __name__ == "__main__":
    unittest.main()
