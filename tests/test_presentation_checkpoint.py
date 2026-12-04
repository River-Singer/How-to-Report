"""A computed export, a frozen Run and an optional controller meet at the normal CLI."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SKILL = PROJECT / "skill-src/how-to-report"
ENGINE = SKILL / "scripts/report_engine.py"
sys.path[:0] = [str(ENGINE.parent), str(PROJECT / "skill-src/shared/scripts")]
from presentation_checkpoint import checkpoint
from presentation_controller import bind_artifact, new_control_state, record_check


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class CheckpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name).resolve()
        cls.run_dir = cls.root / "example"
        runpy.run_path(str(SKILL / "references/examples/audience-handoff.py"))["prepare"](cls.run_dir)
        cls.author = cls.run_dir / "operations.json"
        author = read(cls.author)
        author["pages"].append({"id": "follow-up", "kind": "layout", "layout_version": "0.1", "job": "Arrange a follow-up",
                                "layout": {"id": "follow-up-text", "type": "leaf",
                                           "element": {"type": "text", "text": "Record the next meeting date."}}})
        save(cls.author, author)
        cls.build = cls.root / "built"
        cls.deck = cls.root / "out.pptx"
        cmd = [sys.executable, "-B", str(ENGINE), "build", "--geometry-policy", "computed",
               "--input", str(cls.author), "--output", str(cls.build), "--pptx", str(cls.deck)]
        response = subprocess.run(cmd, cwd=cls.root, capture_output=True, encoding="utf-8", check=False)
        if response.returncode:
            raise AssertionError(response.stderr)
        cls.command = json.loads(response.stdout)["checkpoint_command"]

    def test_build_discovery_reads_one_page_and_traces_primary_message(self):
        response = subprocess.run(self.command + ["--author", str(self.author), "--run", str(self.run_dir)],
                                  cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(response.returncode, 0, response.stderr)
        report = json.loads(response.stdout)
        self.assertEqual(report["artifact_sha256"], hashlib.sha256(self.deck.read_bytes()).hexdigest())
        self.assertEqual(report["page"]["part"], "ppt/slides/slide1.xml")
        self.assertEqual(report["author_comparison"], "matches")
        self.assertEqual(report["requested_reviews"], {})
        self.assertEqual(report["message_contract"]["source_refs"]["items"][0]["target_ref"], {"id": "claim", "revision": 1})
        self.assertEqual(report["sources"]["declared_work"]["items"][0]["id"], "unknown")
        self.assertEqual(report["sources"]["run_bindings"]["items"][0]["live_comparison"], "exact_closure_matches")
        self.assertEqual(report["content"]["semantic_quality"], "not_assessed")
        self.assertEqual(report["external_reviews"], "unobserved")
        self.assertEqual(report["pagination"]["semantic_review"], "not_performed")
        self.assertFalse(report["pagination"]["search_performed"])
        self.assertEqual(report["controller"], {"status": "not_supplied"})
        second = checkpoint(self.deck, self.build, page="follow-up")
        self.assertEqual(second["message_contract"], {"status": "not_declared"})
        self.assertEqual(second["sources"]["scope"], "document_source_closures")
        self.assertEqual(second["sources"]["page_node_mapping"], "not_established")
        self.assertEqual(second["sources"]["declared_work"], report["sources"]["declared_work"])
        with self.assertRaisesRegex(ValueError, "node_id"):
            checkpoint(self.deck, self.build, node="absent")

    def test_external_artifact_only_and_wrong_artifact_author_or_page(self):
        foreign = checkpoint(self.deck, reviews=["content"])
        self.assertEqual(foreign["mode"], "artifact_only")
        self.assertEqual(foreign["message_contract"], "unknown")
        self.assertEqual(foreign["page"]["part"], "ppt/slides/slide1.xml")
        with self.assertRaisesRegex(ValueError, "no observed id"):
            checkpoint(self.deck, self.build, page="another-page")
        with self.assertRaisesRegex(ValueError, "current author differs"):
            checkpoint(self.deck, self.build, author_path=self.run_dir / "procurement.json")
        bad = self.root / "other.pptx"
        bad.write_bytes(self.deck.read_bytes() + b"changed")
        Path(str(bad) + ".final-binding.json").write_bytes(Path(str(self.deck) + ".final-binding.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            checkpoint(bad, self.build)
        with self.assertRaisesRegex(ValueError, "cannot inspect PPTX"):
            checkpoint(self.author)

    def test_changed_proof_and_missing_receipt_do_not_fall_back_to_another_mode(self):
        path = self.build / "pagination-review.json"
        original = path.read_bytes()
        try:
            path.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "checked input bytes differ"):
                checkpoint(self.deck, self.build)
            path.unlink()
            with self.assertRaises(OSError):
                checkpoint(self.deck, self.build)
        finally:
            path.write_bytes(original)

    def test_run_related_work_uses_exact_refs_and_changed_source_is_rejected(self):
        live = self.run_dir / "run.json"
        old = live.read_bytes()
        self.addCleanup(live.write_bytes, old)
        record = read(live)
        record["tasks_ref"] = "work.json"
        task = {"id": "review", "revision": 1, "objective": "Read the source for this claim", "completion": "Attach reading notes",
                "prerequisites": [], "input_refs": [{"id": "claim", "revision": 1}], "result_refs": [], "status": "planned"}
        save(self.run_dir / "work.json", {"contract_version": "0.1", "run_id": record["run_id"], "tasks": [task]})
        save(live, record)
        result = checkpoint(self.deck, self.build, run=self.run_dir)
        rows = result["sources"]["declared_work"]["items"]
        self.assertTrue(any(r.get("objective") == task["objective"] and r["source"] == "live_related_task" for r in rows))
        log = self.run_dir / "log.txt"
        self.addCleanup(log.write_bytes, log.read_bytes())
        log.write_text("changed source evidence", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "closure changed"):
            checkpoint(self.deck, self.build, run=self.run_dir)

    def test_controller_and_actual_check_evidence(self):
        state = bind_artifact(new_control_state(read(self.author), required_checks=["content_review"]), self.deck)
        detail, ctl = self.root / "check.txt", self.root / "control.json"
        detail.write_text("Scope-limited reading of the visible claim.", encoding="utf-8")
        state = record_check(state, "content_review", "pass", str(detail), method="compare", scope="one claim")
        save(ctl, state)
        report = checkpoint(self.deck, self.build, controller=ctl, reviews=["content"])
        observed = report["controller"]["content_review"]
        self.assertEqual((observed["status"], observed["recorded_result"], observed["scope"]), ("recorded", "pass", "one claim"))
        evidence = report["requested_reviews"]["content"]["evidence"]
        self.assertEqual(evidence["controller"]["detail_path"], str(detail))
        self.assertTrue(evidence["controller"]["detail_bytes_match"])
        self.assertEqual(report["content"]["semantic_quality"], "not_assessed")
        detail.write_text("replaced record", encoding="utf-8")
        report = checkpoint(self.deck, self.build, controller=ctl, reviews=["content"])
        self.assertEqual(report["requested_reviews"]["content"]["observation"], "unconfirmed")
        state["document_revision"] += 1
        save(ctl, state)
        with self.assertRaisesRegex(ValueError, "controller author identity"):
            checkpoint(self.deck, self.build, controller=ctl)

    def test_frozen_claim_is_distinguished_from_reselected_live_revision(self):
        record_path, semantic_path = self.run_dir / "run.json", self.run_dir / "semantic.json"
        for path in (record_path, semantic_path):
            self.addCleanup(path.write_bytes, path.read_bytes())
        record, semantic = read(record_path), read(semantic_path)
        old = next(n for n in semantic["nodes"] if n["id"] == "claim")
        new = {"id": old["id"], "revision": 2}
        semantic["nodes"].append({**old, **new, "text": "Revised registered claim"})
        semantic["bd"]["focus_refs"] = [new]
        record["version_state"] = {"version": "0.1", "selections": [
            {"decision_id": "change", "target": new, "reason": "accepted revised claim"}], "acceptances": []}
        save(record_path, record)
        save(semantic_path, semantic)
        report = checkpoint(self.deck, self.build, run=self.run_dir)
        source = report["sources"]["run_bindings"]["items"][0]
        self.assertEqual(source["live_comparison"], "frozen_selection_superseded")
        self.assertIn({"id": "claim", "revision": 1}, source["superseded"]["items"])
        self.assertEqual(report["message_contract"]["source_refs"]["items"][0]["target_ref"]["revision"], 1)

    def test_trial_performed_and_recorded_separately_from_semantic_verdict(self):
        build, deck = self.root / "paginated", self.root / "paginated.pptx"
        cmd = [sys.executable, "-B", str(ENGINE), "build", "--input",
               str(SKILL / "assets/design-system/examples/pagination-resize.json"), "--output", str(build), "--pptx", str(deck)]
        response = subprocess.run(cmd, cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(response.returncode, 0, response.stderr)
        result = checkpoint(deck, build, reviews=["pagination"])
        self.assertEqual(result["requested_reviews"]["pagination"]["observation"], "candidates_measured")
        self.assertEqual(result["pagination"]["semantic_review"], "caller_declarations_only")
        self.assertEqual(result["pagination"]["independent_review"], "not_verified")

    def test_audit_return_verifies_target_scoped_work_and_missing_checks(self):
        import audit_handoff as audit
        workspace = self.root / "audit"
        workspace.mkdir()
        target = {"id": "deliverable", "revision": 3}
        record = {"contract_version": "0.1", "run_id": "reading", "mode": "audit", "work_status": "in_progress",
                  "sources": [{**target, "role": "audit_target", "ref": self.deck.as_posix(),
                               "content_hash": hashlib.sha256(self.deck.read_bytes()).hexdigest()}],
                  "artifacts": [], "checks": []}
        save(workspace / "run.json", record)
        brief, plan, first, findings, returned = [workspace / (name + ".json") for name in
                                                 ("brief", "plan", "first", "findings", "returned")]
        save(brief, audit.envelope("brief", goal="check the evidence", sources=[],
                                   items=[{"id": "decision", "locator": "Slide 1 title", "question": "Which source supports the title?"}]))
        save(plan, audit.plan(brief, self.deck, *audit.exact(target)))
        note = workspace / "note.md"
        note.write_text("Fixture reading of the title", encoding="utf-8")
        save(first, audit.first_read(workspace, note, "unknown"))
        save(findings, audit.envelope("findings", plan_sha256=audit.snapshot(plan)["sha256"],
                                      first_read_sha256=audit.snapshot(first)["sha256"], items=[]))
        save(returned, audit.check(workspace, plan, first, findings))
        report = checkpoint(self.deck, self.build, audit_return=returned, reviews=["content"])
        self.assertEqual(report["requested_reviews"]["content"]["observation"], "scoped_audit_return_available")
        result = report["audit_return"]
        self.assertEqual(result["audit_target"]["revision"], 3)
        self.assertEqual(result["unresolved"]["items"][0]["status"], "not_run")
        self.assertEqual(result["independence"], "not_verified_by_command")
        self.assertEqual(result["page_node_mapping"], "free_text_locators_not_resolved")
        second = checkpoint(self.deck, self.build, page="follow-up", audit_return=returned, reviews=["content"])
        self.assertEqual(second["audit_return"]["unresolved"]["items"][0]["locator"], "Slide 1 title")
        evidence = second["requested_reviews"]["content"]["evidence"]
        self.assertEqual(evidence["selected_page_diagnostics"], "content-diagnostics.json#/pages/1")
        self.assertEqual(evidence["artifact_audit"]["return"]["path"], str(returned))
        self.assertEqual(evidence["artifact_audit"]["findings"]["path"], str(findings))
        foreign = checkpoint(self.deck, page="ppt/slides/slide2.xml", audit_return=returned, reviews=["content"])
        self.assertEqual(foreign["audit_return"], result)
        self.assertEqual(foreign["requested_reviews"]["content"]["evidence"], {"artifact_audit": evidence["artifact_audit"]})
        other = self.root / "same-pages-different-bytes.pptx"
        other.write_bytes(self.deck.read_bytes() + b"another export")
        with self.assertRaisesRegex(ValueError, "audited target differs"):
            checkpoint(other, audit_return=returned)
        note.write_text("replaced note", encoding="utf-8")
        with self.assertRaises(ValueError):
            checkpoint(self.deck, self.build, audit_return=returned)

    def test_legacy_build_is_not_a_computed_handoff(self):
        source, build, deck = self.root / "legacy.json", self.root / "legacy", self.root / "legacy.pptx"
        save(source, {"schema_version": "0.1", "project_id": "history", "revision": 1, "brief": {}, "sources": [], "facts": {},
                      "pages": [{"id": "past", "kind": "scene", "elements": [
                          {"id": "past-title", "type": "text", "text": "Historical slide", "frame": [40, 40, 900, 75]}]}]})
        cmd = [sys.executable, "-B", str(ENGINE), "build", "--geometry-policy", "legacy-replay",
               "--input", str(source), "--output", str(build), "--pptx", str(deck)]
        response = subprocess.run(cmd, cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertNotIn("checkpoint_command", json.loads(response.stdout))
        with self.assertRaisesRegex(ValueError, "requires computed geometry"):
            checkpoint(deck, build)

    def test_fixed_multi_page_without_message_contract_or_run(self):
        author = read(self.author)
        author["sources"] = []
        author["pages"] = [{"id": name, "kind": "layout", "layout_version": "0.1", "job": job,
                            "layout": {"id": name + "-body", "type": "leaf", "element": {"type": "text", "text": job}}}
                           for name, job in (("pilot", "核对已经取得的证据"), ("discussion", "讨论下一步的范围"))]
        source, build, deck = self.root / "meeting.json", self.root / "fixed", self.root / "meeting.pptx"
        save(source, author)
        cmd = [sys.executable, "-B", str(ENGINE), "build", "--input", str(source), "--output", str(build), "--pptx", str(deck)]
        response = subprocess.run(cmd, cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(response.returncode, 0, response.stderr)
        result = checkpoint(deck, build, page="discussion", reviews=["pagination"])
        self.assertEqual(result["page"]["slide_num"], 2)
        self.assertEqual(result["requested_reviews"]["pagination"]["observation"], "candidate_search_not_performed")
        self.assertEqual(result["message_contract"]["status"], "not_declared")
        self.assertEqual(result["sources"]["declared_work"]["total"], 0)
        self.assertEqual(result["pagination"]["neighbor_pairs"][0]["pages"], ["pilot", "discussion"])
        with self.assertRaisesRegex(ValueError, "no matching author source"):
            checkpoint(deck, build, run=self.run_dir)


if __name__ == "__main__":
    unittest.main()
