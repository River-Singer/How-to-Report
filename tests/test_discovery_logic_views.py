"""Exercise the normal private logic-view CLI and the same projection used by HTR."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/shared/scripts"
sys.path.insert(0, str(SCRIPTS))
from discovery_logic import project_logic, read_selection
from discovery_state import Snapshot


class LogicViewsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.example = PROJECT / "examples/bd-logic-views"
        self.run = self.work / "run"
        shutil.copytree(self.example / "run", self.run)
        self.semantic_path = self.run / "semantic.json"
        self.semantic = json.loads(self.semantic_path.read_text(encoding="utf-8"))
        self.nodes = {n["id"]: n for n in self.semantic["nodes"]}

    def spec(self, model):
        return read_selection(self.example / (model + ".json"))

    def update(self, spec):
        self.semantic_path.write_text(json.dumps(self.semantic, ensure_ascii=False), encoding="utf-8")
        snapshot = Snapshot(self.run)
        summary = snapshot.summary()
        spec["baseline"] = {field: summary[field] for field in spec["baseline"]}
        return snapshot

    def invoke(self, spec, *args):
        file = self.work / "selection.json"
        file.write_text(json.dumps(spec), encoding="utf-8")
        return subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "discovery_review.py"),
                               str(self.run), "--logic-view", str(file), *args],
                              capture_output=True, encoding="utf-8")

    def inventory(self):
        return {p.relative_to(self.run): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.run.rglob("*") if p.is_file()}

    def test_three_depths_one_selection_no_writes_or_synthetic_edges(self):
        spec = self.spec("process")
        # Hide a middle step, then expose it at analytical depth.
        spec["nodes"][1]["depth"] = "analytical"
        spec["nodes"][2]["depth"] = "executive"
        before = self.inventory()
        result = self.invoke(spec)
        self.assertEqual(0, result.returncode, result.stderr)
        packet = json.loads(result.stdout)
        top, middle, detail = (packet["views"][d] for d in ("executive", "analytical", "evidence"))
        self.assertEqual([], top["edges"])
        self.assertIn("no_visible_edge", [g["role"] for g in top["gaps"]])
        self.assertEqual([("intake@1", "check-scope@1"), ("check-scope@1", "estimate-work@1"),
                          ("estimate-work@1", "authorize@1")], [(e["from_ref"], e["to_ref"]) for e in middle["edges"]])
        self.assertEqual({"precedes"}, {e["relation"] for e in detail["edges"]})
        self.assertFalse(top["sources"])
        single = self.invoke(spec, "--depth", "evidence")
        self.assertEqual(0, single.returncode, single.stderr)
        self.assertEqual({"evidence": detail}, json.loads(single.stdout)["views"])
        self.assertEqual(before, self.inventory())

    def test_direction_scope_status_and_scoped_source_locators(self):
        spec = self.spec("decision")
        packet = project_logic(Snapshot(self.run), spec, "evidence")
        view = packet["views"]["evidence"]
        self.assertEqual([("within@1", "extra@1", "alternative_to"), ("extra@1", "authorize@1", "depends_on")],
                         [(e["from_ref"], e["to_ref"], e["relation"]) for e in view["edges"]])
        source, = view["sources"]
        self.assertEqual("service-sheet@1", source["ref"])
        self.assertEqual("service.md", source["locator"])
        self.assertNotIn(source["locator"], source["label"])
        self.assertTrue({"现行服务", "待核条款", "供应方估算"} <=
                        {b.get("locator") for b in source["bindings"]})
        self.assertTrue(any(d["ref"] == "scope-open@1" and d["role"] == "unknown" for d in view["disclosures"]))
        self.semantic["nodes"].append({"kind": "context", "id": "other", "revision": 1, "text": "Other decision"})
        self.nodes["within"]["uses"] = [{"id": "other", "revision": 1}]
        with self.assertRaisesRegex(ValueError, "context conflicts"):
            project_logic(self.update(spec), spec)

    def test_exact_argument_preserved_with_hidden_premises_counter_and_unknown(self):
        for mode in ("all", "any"):
            with self.subTest(mode=mode):
                spec = self.spec("argument")
                spec["material_refs"] = []
                record = self.nodes["budget-argument"]["record"]
                record["premises"]["mode"] = mode
                record["counter_refs"] = [{"id": "scope-open", "revision": 1}]
                self.nodes["scope-open"]["text"] = "<unresolved & contested>"
                spec["nodes"].append({"ref": "scope-open@1", "role": "neutral", "depth": "evidence", "label": "OK"})
                packet = project_logic(self.update(spec), spec)
                for view in packet["views"].values():
                    notes = {(d["role"], d["label"]) for d in view["disclosures"]}
                    self.assertIn(("warrant", record["warrant"]), notes)
                    self.assertIn(("qualifier", record["argumentation"]["qualifier"]), notes)
                    self.assertIn(("counter", "<unresolved & contested>"), notes)
                    self.assertIn(("condition", "<unresolved & contested>"), notes)
                    self.assertIn(("unknown", "<unresolved & contested>"), notes)
                    self.assertTrue(any(role == "premises" and "2 项" in label for role, label in notes))
                evidence = packet["views"]["evidence"]
                self.assertEqual(["premise_" + mode, "premise_" + mode, "conclusion"],
                                 [e["relation"] for e in evidence["edges"]])
                mode_edges = evidence["edges"][:2]
                self.assertEqual({"budget-argument@1"}, {e["to_ref"] for e in mode_edges})
                self.assertEqual({"base@1", "estimate@1"}, {e["from_ref"] for e in mode_edges})
                self.assertEqual("proposal@1", evidence["edges"][-1]["to_ref"])

    def test_wrong_or_ambiguous_version_and_unchecked_direct_edges_rejected(self):
        spec = self.spec("process")
        for change in ({"scope_ref": "mandate@9"}, {"scope_ref": "intake@1"},
                       {"relation_refs": ["intake@1"]}, {"argument_refs": ["intake-to-check@1"]},
                       {"edges": [{"from_ref": "intake@1", "to_ref": "authorize@1"}]},
                       {"nodes": spec["nodes"][:2]}, {"material_refs": ["intake@1", "intake@1"]},
                       {"model_revision": True}, {"baseline": {"run_id": "somewhere-else"}}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    project_logic(Snapshot(self.run), dict(spec, **change), "executive")
        duplicate = deepcopy(self.nodes["intake"])
        duplicate["revision"] = 2
        self.semantic["nodes"].append(duplicate)
        spec["material_refs"] = ["intake@2"]
        with self.assertRaisesRegex(ValueError, "multiple revisions"):
            project_logic(self.update(spec), spec)
        before = self.inventory()
        self.assertNotEqual(0, self.invoke(self.spec("process")).returncode)
        self.assertEqual(before, self.inventory())

    def test_missing_materials_and_metadata_collisions_never_create_business_edges(self):
        spec = self.spec("process")
        spec["nodes"] = spec["nodes"][:2]
        spec["relation_refs"] = []
        for name in ("intake", "check-scope"):
            self.nodes[name]["uses"] = []
        self.nodes["intake"]["links"] = [{"target": {"id": "check-scope", "revision": 1}, "type": "causes"}]
        view = project_logic(self.update(spec), spec)["views"]["evidence"]
        self.assertEqual([], view["sources"])
        self.assertEqual([], view["edges"])
        self.assertEqual({"intake@1", "check-scope@1"}, {g["ref"] for g in view["gaps"] if g["role"] == "missing_source"})
        spec["relation_refs"] = ["service-sheet@1"]
        with self.assertRaisesRegex(ValueError, "declared semantic relation"):
            project_logic(Snapshot(self.run), spec)

    def test_incoming_exact_claim_challenge_and_html_text(self):
        spec = self.spec("argument")
        self.nodes["proposal"]["kind"] = "claim"
        claim = {"id": "proposal", "revision": 1}
        challenge = {"id": "challenge", "revision": 1, "kind": "obligation", "text": "<coverage & scope>",
                     "uses": [claim], "record": {"version": "0.2", "inquiry": {"subject_refs": [claim],
                     "purpose": "Check scope", "question": "Coverage?", "status": "identified", "priority": "high"}}}
        self.semantic["nodes"].append(challenge)
        snapshot = self.update(spec)
        result = self.invoke(spec, "--depth", "executive")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertNotIn(challenge["text"], result.stdout)
        gaps = json.loads(result.stdout)["views"]["executive"]["gaps"]
        self.assertTrue(any(g["ref"] == "challenge@1" and challenge["text"] in g["label"] for g in gaps))
        spec["material_refs"].append("challenge@1")
        view = project_logic(snapshot, spec, "executive")["views"]["executive"]
        self.assertFalse(any(g["role"] == "unselected_inquiry" for g in view["gaps"]))
        selected = next(d for d in view["disclosures"] if d["ref"] == "challenge@1")
        self.assertIn(challenge["text"], selected["label"])
        self.assertIn("已识别", selected["label"])

        reopened = deepcopy(challenge)
        reopened["revision"] = 2
        reopened["record"]["inquiry"].update(status="issued", question="Which exception applies?")
        challenge["record"]["inquiry"]["status"] = "resolved"
        self.semantic["nodes"].append(reopened)
        for view in project_logic(self.update(spec), spec)["views"].values():
            inquiry, = [d for d in view["disclosures"] if d["ref"] == "challenge@1"]
            self.assertEqual("inquiry", inquiry["role"])
            self.assertIn("已解决", inquiry["label"])
            gap, = [g for g in view["gaps"] if g["role"] == "unselected_inquiry"]
            self.assertEqual("challenge@2", gap["ref"])
            self.assertIn("Which exception applies?", gap["label"])
            self.assertIn("已发问", gap["label"])

    def test_scope_constraints_check_scope_and_private_text_only_conditions(self):
        spec = self.spec("process")
        self.nodes["mandate"]["record"] = {"version": "0.1", "scope": "Contract year only",
                                            "condition_refs": [{"id": "scope-open", "revision": 1}]}
        self.nodes["mandate"]["uses"] = [{"id": "scope-open", "revision": 1}]
        self.nodes["scope-open"].pop("text")
        self.nodes["scope-open"]["text_ref"] = "private-condition.md"
        (self.run / "private-condition.md").write_text("Unpublished agreement wording", encoding="utf-8")
        spec["nodes"].append({"ref": "scope-open@1", "label": "Approved", "role": "branch", "depth": "evidence"})
        self.nodes["check-scope"].update(status="verified", verification_refs=["coverage"])
        run_file = self.run / "run.json"
        run = json.loads(run_file.read_bytes())
        run["checks"].append({"id": "coverage", "target": {"id": "check-scope", "revision": 1}, "status": "pass",
                              "method": "Compare steps", "scope": "Internal service only", "detail_ref": "service.md"})
        run_file.write_text(json.dumps(run), encoding="utf-8")
        result = project_logic(self.update(spec), spec)
        for view in result["views"].values():
            notes = {(d["role"], d["label"]) for d in view["disclosures"]}
            self.assertIn(("scope", "Contract year only"), notes)
            self.assertIn(("verification_scope", "coverage · Internal service only"), notes)
            self.assertIn(("condition", "正文见所引版本"), notes)
            self.assertNotIn(("condition", "Approved"), notes)
            self.assertTrue(any(g["ref"] == "scope-open@1" and g["role"] == "external_text" for g in view["gaps"]))
            self.assertNotIn("Unpublished agreement wording", json.dumps(view, ensure_ascii=False))
        ledger = {row["ref"]: row for row in result["views"]["evidence"]["evidence_ledger"]}
        self.assertEqual("private-condition.md", ledger["scope-open@1"]["text_ref"])
        self.assertEqual("Contract year only", ledger["mandate@1"]["record"]["scope"])

    def test_hidden_decision_prerequisite_stays_disclosed(self):
        spec = self.spec("decision")
        for view in project_logic(Snapshot(self.run), spec)["views"].values():
            self.assertIn({"owner_ref": "extra-needs-authority@1", "ref": "authorize@1", "role": "condition",
                           "label": self.nodes["authorize"]["text"]}, view["disclosures"])

    def test_json_is_private_and_source_body_never_inlined(self):
        spec = self.spec("argument")
        source = self.run / "service.md"
        source.write_text("PRIVATE BODY <not replicated>", encoding="utf-8")
        snapshot = self.update(spec)
        packet = project_logic(snapshot, spec)
        self.assertNotIn("PRIVATE BODY", json.dumps(packet, ensure_ascii=False))
        self.assertNotIn("service.md", json.dumps(packet["views"]["executive"]))
        path = self.work / "invalid.json"
        path.write_text('{"scope_ref":"x@1","scope_ref":"y@1"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            read_selection(path)


if __name__ == "__main__":
    unittest.main()
