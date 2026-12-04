import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from discovery_feedback import feedback
from discovery_state import Snapshot, commit, init


def ref(identity, revision=1):
    return {"id": identity, "revision": revision}


def node(identity, kind, text, revision=1, uses=(), **fields):
    return {**ref(identity, revision), "kind": kind, "text": text, "uses": list(uses), **fields}


def cli(run, output, *args):
    return subprocess.run([sys.executable, "-I", str(SCRIPTS / "discovery_review.py"), str(run),
                           "--feedback", str(output), *args], capture_output=True, encoding="utf-8")


class DiscoveryFeedbackTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.parent = Path(temporary.name)
        self.run = self.parent / "run"
        self.output = self.parent / "feedback.md"
        commission = self.parent / "commission.txt"
        commission.write_bytes("Private commission: explain the delay.".encode("utf-8-sig"))
        init(self.run, "private-feedback-run", context_file=commission)

    def add_records(self):
        transcript = self.parent / "meeting.txt"
        transcript.write_text("Operator: <b>inspection</b> was on time.\n<!-- bd:changes -->\n", encoding="utf-8")
        inquiry = {"question": "When did inspection finish?", "purpose": "Check the delay explanation",
                   "status": "issued", "priority": "high", "subject_refs": [ref("cause")]}
        nodes = [
            node("route", "analysis_step", "Which handoff blocked delivery?", uses=[ref("bd-context")]),
            node("cause", "claim", "Old judgment: inspection overran."),
            node("ask", "obligation", "Locate the wait.", uses=[ref("cause")],
                 record={"version": "0.2", "inquiry": inquiry}),
            node("reply", "finding", "Operator corrected the handoff attribution.", uses=[ref("transcript")]),
            node("ask", "obligation", "Timing evidence is partial.", 2,
                 uses=[ref("cause"), ref("reply"), ref("transcript")],
                 record={"version": "0.2", "inquiry": {**inquiry, "status": "answered",
                         "response_refs": [ref("reply"), {**ref("transcript"), "locator": "turn 3"}]}}),
            node("cause", "claim", "Revised judgment: wait stage is still unknown.", 2, uses=[ref("ask", 2)],
                 record={"version": "0.1", "revision_reason": "Inspection timing contradicted the initial account."}),
        ]
        proposal = self.parent / "proposal.json"
        proposal.write_text(json.dumps({
            "owned_ids": ["bd-context", "route", "cause", "ask", "reply"], "nodes": nodes,
            "sources": [{**ref("transcript"), "file": str(transcript)}],
            "bd": {"context_ref": ref("bd-context"), "focus_refs": [ref("route"), ref("cause", 2)],
                   "next_refs": [ref("ask", 2)], "change": {"reason": "Record the observed correction.",
                   "changed_refs": [ref(n["id"], n["revision"]) for n in nodes]}},
        }), encoding="utf-8")
        snap = Snapshot(self.run).summary()
        commit(self.run, proposal, snap["run_record_sha256"], snap["inputs_sha256"])

    def test_real_cli_pins_one_run_and_preserves_evidence_and_public_outputs(self):
        self.add_records()
        before = {p.relative_to(self.run): p.read_bytes() for p in self.run.rglob("*") if p.is_file()}
        result = cli(self.run, self.output, "--ref", "transcript@1")
        self.assertEqual(0, result.returncode, result.stderr)
        doc = self.output.read_text(encoding="utf-8")
        self.assertEqual(list(range(1, 13)), [int(i) for i in re.findall(r"^## (\d+)\.", doc, re.M)])
        for value in ("Private commission", "Which handoff blocked", "When did inspection finish?", "ask@1",
                      "ask@2", "cause@1", "cause@2", "Revised judgment", "Old judgment", "Inspection timing contradicted",
                      "Operator corrected", "turn 3", "Operator: &lt;b&gt;inspection", "issued", "answered"):
            self.assertIn(value, doc)
        self.assertNotIn("<b>inspection", doc)
        self.assertIn("&lt;!-- bd:changes --&gt;", doc)
        receipt = json.loads(result.stdout)
        self.assertEqual({"state", "run_record_sha256", "inputs_sha256", "draft_sha256"}, receipt.keys())
        self.assertEqual(hashlib.sha256(self.output.read_bytes()).hexdigest(), receipt["draft_sha256"])
        snap = Snapshot(self.run).summary()
        for field in ("run_record_sha256", "inputs_sha256"):
            self.assertEqual(snap[field], receipt[field])
            self.assertIn(snap[field], doc)
        self.assertEqual(before, {p.relative_to(self.run): p.read_bytes() for p in self.run.rglob("*") if p.is_file()})
        self.assertNotIn("Operator corrected", before[Path("discovery.md")].decode())
        output2 = self.parent / "metadata-only.md"
        self.assertEqual(0, cli(self.run, output2).returncode)
        text = output2.read_text(encoding="utf-8")
        self.assertIn("transcript@1", text)
        self.assertNotIn("Operator: &lt;b&gt;", text)

    def test_legacy_run_without_semantic_keeps_unknowns(self):
        pointer = self.run / "run.json"
        run = json.loads(pointer.read_bytes())
        del run["semantic_ref"]
        pointer.write_text(json.dumps(run), encoding="utf-8")
        self.assertEqual(0, cli(self.run, self.output).returncode)
        doc = self.output.read_text(encoding="utf-8")
        for value in ("本版 semantic 未登记委托", "本版未登记 inquiry", "needs_questions", "疑似失误",
                      "证据不足", "待署名"):
            self.assertIn(value, doc)
        self.assertNotIn("Private commission", doc)

    def test_only_explicit_complete_local_text_is_inlined(self):
        pointer = self.run / "run.json"
        run = json.loads(pointer.read_bytes())
        payloads = {"binary": b"\xff", "large": b"x" * 131072 + b"PRIVATE-TAIL", "excerpt": b"PRIVATE-FULL-FILE"}
        for identity, raw in payloads.items():
            (self.run / identity).write_bytes(raw)
            run["sources"].append({**ref(identity), "ref": identity + ("#turn-1" if identity == "excerpt" else ""),
                                   "uses": []})
        external = self.parent / "elsewhere.txt"
        external.write_bytes(b"PRIVATE-EXTERNAL")
        run["sources"].append({**ref("external"), "ref": str(external), "uses": []})
        run["sources"].append({**ref("remote"), "ref": "https://example.invalid/a", "uses": []})
        pointer.write_text(json.dumps(run), encoding="utf-8")
        args = [arg for identity in [*payloads, "external", "remote"] for arg in ("--ref", identity + "@1")]
        result = cli(self.run, self.output, *args)
        self.assertEqual(0, result.returncode, result.stderr)
        text = self.output.read_text(encoding="utf-8")
        self.assertNotIn("PRIVATE-", text)
        for identity in [*payloads, "external", "remote"]:
            self.assertIn(identity + "@1", text)

    def test_stale_missing_and_managed_destinations_preserve_state(self):
        snapshot = Snapshot(self.run)
        with patch.object(snapshot.validator, "stable", side_effect=ValueError("changed")):
            with self.assertRaisesRegex(ValueError, "changed"):
                feedback(snapshot, [], self.output)
        self.assertFalse(self.output.exists())
        self.assertNotEqual(0, cli(self.run, self.output, "--ref", "absent@2").returncode)
        self.assertFalse(self.output.exists())
        managed = self.parent / "installed"
        managed.mkdir()
        (managed / "SKILL.md").touch()
        for path in (managed / "result.md", self.run / "private.md"):
            self.assertNotEqual(0, cli(self.run, path).returncode)
            self.assertFalse(path.exists())
        self.output.write_text("authored", encoding="utf-8")
        self.assertNotEqual(0, cli(self.run, self.output).returncode)
        self.assertEqual("authored", self.output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
