"""Synthetic exact revisions and real reporting writer; no models or external services."""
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
def ref(identity):
    return {"id": identity, "revision": 1}


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="htr-bd-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        scripts = self.root / "installed" / "scripts"
        for owner in ("how-to-report", "shared"):
            shutil.copytree(PROJECT / "skill-src" / owner / "scripts", scripts, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        self.script = scripts / "report_handoff.py"
        self.run = self.root / "run"
        self.run.mkdir()
        self.source = self.run / "ledger.txt"
        self.source.write_bytes(b"Only pilot A supplied data.\n")
        (self.run / "semantic.json").write_text(json.dumps({
            "contract_version": "0.1", "run_id": "pilot", "nodes": [
                {**ref("claim-pilot"), "kind": "claim", "text": "Consider expansion."},
                {**ref("unrelated"), "kind": "claim", "text": "A different project."},
                {**ref("obligation-benefit"), "kind": "obligation", "text": "Verify labor release.",
                 "uses": [ref("claim-pilot")], "record": {"version": "0.2", "inquiry": {
                     "question": "Who used the time?", "purpose": "Evaluate the claimed benefit.",
                     "priority": "high", "status": "issued", "subject_refs": [ref("claim-pilot")]}}}
            ]}), encoding="utf-8")
        self.save_run({"contract_version": "0.1", "run_id": "pilot", "mode": "analyze-first", "work_status": "in_progress",
                       "sources": [{**ref("ledger"), "ref": "ledger.txt", "uses": []}],
                       "artifacts": [], "checks": [], "semantic_ref": "semantic.json"})
        self.input = self.root / "message.json"

    def save_run(self, obj):
        (self.run / "run.json").write_text(json.dumps(obj), encoding="utf-8")

    def run_json(self):
        return json.loads((self.run / "run.json").read_bytes())

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-I", "-B", str(self.script), *map(str, args)], capture_output=True)
        self.assertEqual(ok, result.returncode == 0, result.stderr.decode() + result.stdout.decode())
        return json.loads(result.stdout if ok else result.stderr)

    def message(self, kind):
        obj = self.cli("contract", kind)
        obj.update(self.cli("baseline", self.run))
        return obj

    def submit(self, msg, *, record=True, ok=True):
        self.input.write_text(json.dumps(msg, ensure_ascii=False), encoding="utf-8")
        return self.cli("record" if record else "check", self.run, "--input", self.input, ok=ok)

    def test_public_handoff_is_questions_only_while_answers_and_basis_remain_available(self):
        msg = self.message("challenge")
        msg["payload"]["resolved_parts"] = ["A组材料已登记在本期台账。"]
        invalid = deepcopy(msg)
        invalid["payload"]["question"] = "请确认A组本期工时的口径。"
        before = (self.run / "run.json").read_bytes()
        for record in (False, True):
            self.submit(invalid, record=record, ok=False)
        self.assertEqual(before, (self.run / "run.json").read_bytes())
        for record in (False, True, True):
            result = self.submit(msg, record=record)
            self.assertEqual(result["questions"], [msg["payload"]["question"]])
        artifact = self.run_json()["artifacts"][-1]
        self.assertEqual(json.loads((self.run / artifact["ref"]).read_bytes()), msg)
        self.assertNotIn("questions", self.submit(self.message("answer")))
        review = self.message("review")
        review["payload"]["new_questions"] = ["同期间有哪些记录能核对复核工时？", "复核已全部完成。"]
        self.submit(review, ok=False)
        review["payload"]["new_questions"] = []
        self.assertEqual(self.submit(review)["questions"], [])

    def test_history_preserves_registered_declarative_challenge_without_republishing_it(self):
        msg = self.message("challenge")
        msg["payload"]["question"] = "Assess the pilot cash savings."
        raw = json.dumps(msg, ensure_ascii=False).encode("utf-8")
        (self.run / "old.json").write_bytes(raw)
        state = self.run_json()
        state["artifacts"].append({**ref("handoff-challenge-01"), "ref": "old.json",
                                   "content_hash": hashlib.sha256(raw).hexdigest(),
                                   "version_note": "Registered BD–HTR handoff via bd-htr-handoff/1"})
        self.save_run(state)
        result = self.submit(msg)
        self.assertEqual(result["scope"], "historical_registration_only")
        self.assertEqual(result["question_status"], "author_question_needed")
        self.assertEqual(result["questions"], [])
        self.assertEqual(self.run_json(), state)
        self.assertEqual((self.run / "old.json").read_bytes(), raw)
        self.assertNotIn("questions", self.submit(self.message("answer")))

    def test_answer_review_rechallenge_chain_and_idempotence(self):
        original = (self.run / "semantic.json").read_bytes()
        challenge = self.message("challenge")
        initial = self.run_json()
        self.assertEqual(self.submit(challenge, record=False)["state"], "checked")
        self.assertEqual(initial, self.run_json())
        self.assertEqual(self.submit(challenge)["state"], "registered")
        state = self.run_json()
        self.assertEqual(self.submit(challenge)["state"], "already_registered")
        self.assertEqual(state, self.run_json())
        altered = deepcopy(challenge)
        altered["payload"]["question"] = "another question"
        self.assertIn("collision", self.submit(altered, ok=False)["error"])
        work = self.message("work_order")
        self.submit(work)
        answer = self.message("answer")
        answer["reply_to"] = ref("handoff-work_order-01")
        bad = deepcopy(answer)
        bad["scope"] = "B组"
        self.assertIn("scope", self.submit(bad, ok=False)["error"])
        bad = deepcopy(answer)
        bad["payload"]["answers"][0]["evidence_refs"][0]["locator"] = "B组单据"
        self.assertIn("locator", self.submit(bad, ok=False)["error"])
        bad["source_refs"].append(deepcopy(bad["payload"]["answers"][0]["evidence_refs"][0]))
        self.assertIn("work_order", self.submit(bad, ok=False)["error"])
        self.submit(answer)
        review = self.message("review")
        self.submit(review)
        reopening = self.message("challenge")
        reopening.update(message_id="reopen", reply_to=ref("handoff-review-01"))
        reopening["payload"]["reopen_reason"] = "The reply only covered time, not cash."
        self.submit(reopening)
        self.assertEqual(original, (self.run / "semantic.json").read_bytes())
        self.assertEqual(self.run_json()["artifacts"][-1]["uses"],
                         [ref("claim-pilot"), ref("handoff-review-01"), ref("ledger"), ref("obligation-benefit")])
        self.assertEqual(self.run_json()["checks"], [])

    def test_three_rounds_on_new_baselines_and_historical_replay(self):
        semantic_bytes = (self.run / "semantic.json").read_bytes()
        parent = None
        for round_number in range(1, 4):
            for kind in ("challenge", "answer", "review"):
                msg = self.message(kind)
                msg.update(message_id=f"{kind}-{round_number}", reply_to=parent)
                if kind == "challenge" and parent:
                    msg["payload"]["reopen_reason"] = f"New item in round {round_number}"
                self.assertEqual(msg["baseline"], self.cli("baseline", self.run)["baseline"])
                recorded = self.submit(msg)
                self.assertEqual(recorded["state"], "registered")
                parent = recorded["artifact_ref"]
                if round_number == 1 and kind == "answer":
                    original_answer = msg
        self.assertEqual(self.submit(original_answer, record=False)["scope"], "historical_registration_only")
        self.assertEqual(len(self.run_json()["artifacts"]), 9)
        self.assertEqual(self.run_json()["checks"], [])
        self.assertEqual((self.run / "semantic.json").read_bytes(), semantic_bytes)

    def test_trace_distinguishes_answer_review_revised_judgment_and_exact_report_use(self):
        nodes = json.loads((self.run / "semantic.json").read_bytes())["nodes"]
        self.run = self.root / "research"

        def installed(tool, *args):
            process = subprocess.run([sys.executable, "-I", "-B", str(self.script.with_name(tool + ".py")),
                                      *map(str, args)], capture_output=True)
            self.assertEqual(process.returncode, 0, process.stderr.decode() + process.stdout.decode())
            return json.loads(process.stdout)

        installed("discovery_state", "init", self.run, "--run-id", "pilot", "--context", "Which labor savings can be supported?")
        def commit(rows, sources):
            proposal = {"owned_ids": ["bd-context", "claim-pilot", "obligation-benefit", "unrelated"],
                        "sources": sources, "nodes": rows,
                        "bd": {"context_ref": ref("bd-context"), "focus_refs": [ref("claim-pilot")],
                               "next_refs": [ref("obligation-benefit")], "change": {"reason": "Review the new evidence.",
                               "changed_refs": [{k: n[k] for k in ("id", "revision")} for n in rows]}}}
            path = self.root / "proposal.json"
            path.write_text(json.dumps(proposal), encoding="utf-8")
            base = self.cli("baseline", self.run)["baseline"]
            installed("discovery_state", "commit", self.run, "--proposal", path, "--expect-run-sha256",
                      base["run_record_sha256"], "--expect-inputs-sha256", base["inputs_sha256"])

        commit(nodes, [{**ref("ledger"), "file": str(self.source)}])
        self.submit(self.message("challenge"))
        answer_message = self.message("answer")
        self.submit(answer_message)
        review_message = self.message("review")
        self.submit(review_message)
        tracing = ("trace", self.run, "--message", "handoff-answer-01@1")
        first = self.cli(*tracing)
        self.assertEqual(first["answers"][0]["evidence_refs"][0]["id"], "ledger")
        self.assertEqual(first["reviews"][0]["dispositions"][0]["status"], "partially_supported")
        self.assertEqual(first["answer_context"], {k: v for k, v in answer_message["payload"].items()
                                                   if k not in ("answers", "disconfirming_refs")})
        self.assertEqual(first["reviews"][0], {"ref": ref("handoff-review-01"), **review_message["payload"]})
        self.assertEqual(first["followups"], [])
        self.assertIsNone(first["report"])
        version2 = {"id": "claim-pilot", "revision": 2}
        obligation2 = {"id": "obligation-benefit", "revision": 2}
        review = ref("handoff-review-01")
        answer = ref("handoff-answer-01")
        commit([{**obligation2, "kind": "obligation", "uses": [review, answer], "text": "Which shifts changed?"},
                {**version2, "kind": "claim", "uses": [obligation2, ref("ledger")],
                 "text": "Only pilot time was measured.", "record": {"version": "0.1",
                 "revision_reason": "Payroll is outside the observed scope."}},
                {"id": "unrelated", "revision": 2, "kind": "claim", "uses": [review], "text": "Other work."}], [])
        def register_report(revision, uses):
            base = self.cli("baseline", self.run)["baseline"]
            path = self.root / "report.md"
            path.write_text("Pilot result revision " + str(revision), encoding="utf-8")
            installed("report_versions", "register", self.run, "--id", "report", "--kind", "artifact",
                      "--revision", revision, "--file", path, "--uses", uses, "--reason", "Published report.",
                      "--expect-run-sha256", base["run_record_sha256"])
        register_report(1, "claim-pilot@1")
        register_report(2, "claim-pilot@2")
        before = {p: p.read_bytes() for p in self.run.rglob("*") if p.is_file()}
        old = self.cli(*tracing, "--report", "report@1")
        new = self.cli("trace", self.run, "--message", "handoff-review-01@1", "--report", "report@2")
        self.assertEqual(old["report"]["direct_subject_uses"], [{"target": ref("claim-pilot"), "relation": "original"}])
        self.assertEqual(new["report"]["direct_subject_uses"], [{"target": version2, "relation": "traced_revision"}])
        self.assertEqual([r["ref"] for r in new["followups"]], [obligation2, version2])
        claim = new["followups"][1]
        self.assertEqual(claim["adoptions"][0]["uses_path"], [version2, obligation2, review])
        self.assertEqual([r["ref"] for r in old["followups"]], [obligation2, version2])
        self.assertEqual([link["uses_path"] for link in old["followups"][1]["adoptions"]],
                         [[version2, obligation2, answer], [version2, obligation2, review]])
        self.assertIn("Payroll", claim["revision_reason"])
        self.assertEqual(new["answer_ref"], ref("handoff-answer-01"))
        self.cli(*tracing, "--report", "ledger@1", ok=False)
        self.cli("trace", self.run, "--message", "handoff-challenge-01@1", ok=False)
        self.assertEqual(before, {p: p.read_bytes() for p in self.run.rglob("*") if p.is_file()})

    def test_stale_inputs_cross_run_bad_refs_and_wrong_question_do_not_commit(self):
        msg = self.message("challenge")
        self.source.write_bytes(b"New evidence; unchanged root JSON")
        self.assertIn("baseline", self.submit(msg, ok=False)["error"])
        msg = self.message("challenge")
        for field, value in (("run_id", "another"), ("subject_refs", [ref("unrelated")]),
                             ("proof_refs", [ref("ledger")]), ("subject_refs", [{"id": "claim-pilot", "revision": True}]),
                             ("source_refs", [ref("ledger")])):
            with self.subTest(field=field):
                bad = dict(msg, **{field: value})
                self.submit(bad, ok=False)
        self.assertEqual(self.run_json()["artifacts"], [])

    def test_registered_pptx_snapshot_traces_original_and_revised_wording_at_normal_cli(self):
        run = self.run_json()
        (self.run / "note.txt").write_text("Timing scope", encoding="utf-8")
        run["sources"].append({**ref("note"), "ref": "note.txt"})
        self.save_run(run)
        for kind in ("challenge", "answer", "review"):
            message = self.message(kind)
            if kind == "answer":
                message["source_refs"].append({**ref("note"), "locator": "Scope"})
            self.submit(message)
        semantic_path = self.run / "semantic.json"
        semantic = json.loads(semantic_path.read_bytes())
        revised = {"id": "claim-pilot", "revision": 2}
        semantic["nodes"].append({**revised, "kind": "claim", "text": "Only pilot time was measured.",
                                  "uses": [ref("handoff-review-01")]})
        semantic_path.write_text(json.dumps(semantic), encoding="utf-8")

        skill = PROJECT / "skill-src/how-to-report"
        engine = skill / "scripts/report_engine.py"
        shutil.copytree(skill / "runtime", self.script.parents[1] / "runtime",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        def invoke(script, *args):
            response = subprocess.run([sys.executable, "-B", str(script), *map(str, args)], capture_output=True)
            self.assertEqual(response.returncode, 0, response.stderr.decode() + response.stdout.decode())
            return json.loads(response.stdout)

        author = {"schema_version": "0.1", "project_id": "trace", "revision": 1, "brief": {"audience": "Reviewers"},
                  "facts": {}, "sources": [], "pages": []}
        for number, text in enumerate(("Consider expansion.", "Only pilot time was measured."), 1):
            target = {"id": "claim-pilot", "revision": number}
            source = ref("snapshot-" + str(number))
            adopted = [target, ref("ledger"), ref("note")]
            identity = invoke(engine, "source-identity", "--run", self.run, "--selection", "frozen",
                              "--ref", f"claim-pilot@{number}", "--ref", "ledger@1", "--ref", "note@1")
            author["sources"].append({**source, "binding": {"kind": "run", "run_id": "pilot", "ref": "run.json",
                "selection": "frozen", "refs": adopted, "sha256": identity["sha256"]}})
            node = f"judgment-{number}"
            author["pages"].append({"id": f"page-{number}", "kind": "layout", "layout_version": "0.1",
                "job": "Describe the scoped finding", "layout": {"id": node, "type": "leaf",
                "element": {"type": "text", "text": text}}, "design_brief": {"version": "0.1",
                "audience_move": "Understand the observation", "messages": [{"node_id": node, "claim_kind": "synthesis",
                "semantic_ref": {"source_ref": source, "target_ref": target}, "wording": "verbatim",
                "evidence_refs": [{"source_ref": source, "target_ref": ref("ledger"), "locator": "Totals row"},
                                  {"source_ref": source, "target_ref": ref("note"),
                                   **({"locator": "Scope"} if number == 1 else {})}]}]}})
        author_path = self.run / "slides.json"
        author_path.write_text(json.dumps(author), encoding="utf-8")
        build, deck = self.root / "built", self.root / "report.pptx"
        invoke(engine, "build", "--geometry-policy", "computed", "--input", author_path, "--output", build, "--pptx", deck)
        original = deck.read_bytes()
        def register(revision):
            base = self.cli("baseline", self.run)["baseline"]
            invoke(self.script.with_name("report_versions.py"), "register", self.run, "--kind", "artifact",
                   "--id", "report", "--revision", revision, "--file", deck, "--uses", "claim-pilot@2",
                   "--reason", "Published report", "--expect-run-sha256", base["run_record_sha256"])
        register(1)
        deck.write_bytes(original + b"replaced")
        register(2)
        deck.unlink()
        args = ("trace", self.run, "--message", "handoff-review-01@1")
        before = {p: hashlib.sha256(p.read_bytes()).digest() for p in self.root.rglob("*") if p.is_file()}
        report = self.cli(*args, "--report", "report@1", "--build-dir", build)["report"]
        self.assertEqual(report["registered_origin"]["filename"], "report.pptx")
        self.assertEqual(report["direct_subject_uses"], [{"target": revised, "relation": "traced_revision"}])
        page_trace = report["page_trace"]
        self.assertEqual(page_trace["artifact_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual([(r["page_id"], r["target_ref"]["revision"], r["relation"], r["text"])
                          for r in page_trace["usages"] if r["role"] == "semantic"],
                         [("page-1", 1, "original", "Consider expansion."),
                          ("page-2", 2, "followup", "Only pilot time was measured.")])
        evidence_uses = [r for r in page_trace["usages"] if r["role"] == "evidence"]
        self.assertEqual([r["relation"] for r in evidence_uses], ["related_evidence"] * 4)
        locations = [r["handoff_location"] for r in evidence_uses]
        self.assertEqual([r["status"] for r in locations], ["different_locator_text", "same_locator_text",
                                                            "different_locator_text", "page_locator_unreported"])
        self.assertEqual([locations[i]["matching_evidence_indices"] for i in (0, 2, 3)], [[], [], []])
        index, = locations[1]["matching_evidence_indices"]
        self.assertEqual(page_trace["handoff_evidence"][index],
                         {"role": "answer_source", "message_ref": ref("handoff-answer-01"),
                          "target_ref": {**ref("note"), "locator": "Scope"}})
        self.assertIn("answer_evidence", {r["role"] for r in page_trace["handoff_evidence"]})
        self.cli(*args, "--report", "report@2", "--build-dir", build, ok=False)
        self.assertIn("--report", self.cli(*args, "--build-dir", build, ok=False)["error"])
        self.assertNotIn("page_trace", self.cli(*args, "--report", "report@2")["report"])
        self.assertEqual(before, {p: hashlib.sha256(p.read_bytes()).digest() for p in self.root.rglob("*") if p.is_file()})

    def test_writer_rechecks_input_bytes_and_handles_a_completed_concurrent_retry(self):
        self.input.write_text(json.dumps(self.message("challenge")), encoding="utf-8")
        program = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import report_handoff as h
original = h.mutate
run, msg = Path(sys.argv[2]), Path(sys.argv[3])
mode = sys.argv[4]
def competing(*args, **kwargs):
    if mode == 'concurrent':
        original(*args, **kwargs)
    else:
        first = kwargs['precondition']
        def changed(view):
            first(view)
            msg.write_bytes(msg.read_bytes() + b' ')
        kwargs['precondition'] = changed
    return original(*args, **kwargs)
h.mutate = competing
raise SystemExit(h.main(['record', str(run), '--input', str(msg)]))
"""
        def invoke(mode):
            return subprocess.run([sys.executable, "-I", "-B", "-c", program, str(self.script.parent),
                                   str(self.run), str(self.input), mode], capture_output=True)
        original = (self.run / "run.json").read_bytes()
        result = invoke("changed")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(original, (self.run / "run.json").read_bytes())
        result = invoke("concurrent")
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(json.loads(result.stdout)["state"], "already_registered")
        self.assertEqual(len(self.run_json()["artifacts"]), 1)

    def test_audit_bound_to_local_host_receipt_and_scoped_pass_evidence(self):
        for kind in ("challenge", "answer", "review"):
            self.submit(self.message(kind))
        draft = self.message("audit")
        self.assertEqual(self.submit(draft, record=False)["state"], "checked")
        audit = deepcopy(draft)
        p = audit["payload"]
        p.update(result="pass", method_review=["核对样本范围"], check_ids=["audit-pass"])
        self.submit(audit, ok=False)
        p["independence_receipt_ref"] = ref("handoff-answer-01")
        self.assertIn("receipt", self.submit(audit, ok=False)["error"])
        receipt = {"protocol": "bd-htr-execution/1", "purpose": "audit", "run_id": "pilot",
                   "message_id": audit["message_id"],
                   "audit": {**{f: deepcopy(p[f]) for f in ("result", "check_ids", "findings", "conditions", "method_review", "calculation_review")},
                             **{f: deepcopy(audit[f]) for f in ("subject_refs", "proof_refs", "source_refs")}},
                   "scope": audit["scope"], "target_ref": audit["reply_to"], "host_context_id": "host",
                   "worker_context_id": "standalone-review", "controls": {
                       k: {"status": "verified", "mechanism": "synthetic test mechanism",
                           "evidence_ref": {**ref("host-log"), "locator": k}}
                       for k in ("conversation", "peer", "memory", "write", "tools_sources")}}
        log = b"synthetic fixture: actual host controls would be recorded here"
        (self.run / "trace.log").write_bytes(log)
        (self.run / "audit.md").write_bytes(b"Synthetic manual scope check record")
        run = self.run_json()
        run["artifacts"].append({**ref("host-log"), "ref": "trace.log", "uses": [audit["reply_to"]],
                                 "content_hash": hashlib.sha256(log).hexdigest()})
        run["artifacts"].append({**ref("receipt"), "ref": "receipt.json", "uses": [ref("host-log")]})
        run["checks"].append({"id": "audit-pass", "target": ref("claim-pilot"), "status": "pass",
                              "scope": "B组", "detail_ref": "audit.md", "method": "Cross-check time records"})
        def save_receipt():
            raw = json.dumps(receipt).encode()
            (self.run / "receipt.json").write_bytes(raw)
            run["artifacts"][-1]["content_hash"] = hashlib.sha256(raw).hexdigest()
            self.save_run(run)
            audit.update(self.cli("baseline", self.run))

        save_receipt()
        p["independence_receipt_ref"] = ref("receipt")
        audit.update(self.cli("baseline", self.run))
        self.assertIn("scope", self.submit(audit, ok=False)["error"])
        run["checks"][0]["scope"] = audit["scope"]
        receipt["controls"]["write"]["status"] = "instruction_only"
        save_receipt()
        self.assertIn("unverified isolation control", self.submit(audit, ok=False)["error"])
        receipt["controls"]["write"]["status"] = "verified"
        save_receipt()
        for field, changed in (("result", "hold"), ("conditions", ["Expanded scope"]), ("findings", ["New finding"])):
            bad = deepcopy(audit)
            bad["payload"][field] = changed
            self.assertIn("host receipt", self.submit(bad, ok=False)["error"])
        # Receipt locators can reference a recorded answer as an Artifact. This
        # puts the answer in the audit uses as control evidence, not as a reply.
        receipt["controls"]["write"]["evidence_ref"] = {**ref("handoff-answer-01"), "locator": "payload.method_execution"}
        save_receipt()
        self.submit(audit)
        state = self.run_json()
        self.assertIn(ref("handoff-answer-01"), state["artifacts"][-1]["uses"])
        trace = self.cli("trace", self.run, "--message", "handoff-answer-01@1")
        self.assertEqual([r["ref"] for r in trace["reviews"]], [ref("handoff-review-01")])
        self.assertEqual(state["checks"], run["checks"])


if __name__ == "__main__":
    unittest.main()
