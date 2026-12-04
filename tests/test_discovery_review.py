import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skill-src" / "shared"
SCRIPT = ROOT / "scripts" / "discovery_review.py"
sys.path.insert(0, str(ROOT / "scripts"))
from discovery_state import Snapshot


def ref(identity):
    return {"id": identity, "revision": 1}


class DiscoveryReviewTests(unittest.TestCase):
    def make_run(self, parent: Path):
        run = parent / "run"
        (run / "sources").mkdir(parents=True)
        (run / "checks").mkdir()
        source_bytes = "sampled service records; not a full-year population\n".encode("utf-8")
        (run / "sources" / "sample.txt").write_bytes(source_bytes)
        (run / "checks" / "pass.md").write_text("Three sampled records cross-checked.\n", encoding="utf-8")
        (run / "checks" / "scope.md").write_text("A broader-period check is not covered by this sample.\n", encoding="utf-8")

        nodes = [
            {"id": "ctx", "revision": 1, "kind": "context", "text": "Assess whether the proposed service change is justified.", "status": "proposed", "uses": []},
            {"id": "finding", "revision": 1, "kind": "finding", "text": "Three sampled service records show repeated manual handling.", "status": "proposed", "uses": [ref("src-1")]},
            {
                "id": "arg-1", "revision": 1, "kind": "argument", "text": "The sample supports a limited claim about observed handling.", "status": "proposed", "uses": [ref("finding")],
                "record": {
                    "version": "0.2",
                    "method": "descriptive sample review",
                    "reason": "The available records are a small sample, not a complete population.",
                    "scope": "Three sampled records only.",
                    "premises": {"mode": "all", "refs": [ref("finding")]},
                    "conclusion_ref": ref("claim-1"),
                    "warrant": "Observed records can support a claim about those records, not an unobserved full-year total.",
                    "argumentation": {"scheme_id": "evidence_to_claim", "qualifier": "Within the reviewed sample only.", "critical_questions": ["Is the sample representative?", "Are there other causes?"], "backing_refs": []}
                }
            },
            {
                "id": "claim-1", "revision": 1, "kind": "claim", "text": "Repeated manual handling occurred in the reviewed sample.", "status": "verified", "uses": [ref("arg-1")],
                "verification_refs": ["CHK-PASS", "CHK-DIFFERENT-SCOPE"],
                "verification_scope": "Three sampled records from one operating unit; not a full-year population.",
                "verification_dispositions": [{"check_id": "CHK-DIFFERENT-SCOPE", "disposition": "different_scope", "reason": "The failed check examined a broader period not represented by this sample.", "detail_ref": "checks/scope.md"}],
                "record": {"version": "0.1", "scope": "sample only", "outcome": "limited support"}
            },
            {
                "id": "obl-1", "revision": 1, "kind": "obligation", "text": "Determine whether the sample represents normal operations.", "status": "needs_evidence", "uses": [ref("claim-1")],
                "record": {"version": "0.2", "proof_obligation": {"type": "quantitative", "materiality": "critical", "blocking": True, "success_condition": "Sample coverage and representativeness are established."}, "inquiry": {"question": "What is the source population and sampling method?", "purpose": "Assess representativeness.", "status": "identified", "priority": "high"}}
            }
        ]
        semantic = {
            "contract_version": "0.1", "run_id": "review-test", "nodes": nodes,
            "bd": {"version": "0.1", "checkpoint": 1, "owned_ids": [n["id"] for n in nodes],
                   "context_ref": ref("ctx"), "focus_refs": [ref("claim-1")], "next_refs": [ref("obl-1")],
                   "change": {"reason": "Synthetic test fixture.", "changed_refs": [ref(n["id"]) for n in nodes]}}
        }
        (run / "semantic.json").write_text(json.dumps(semantic, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        run_json = {
            "contract_version": "0.1", "run_id": "review-test", "mode": "analyze-first", "work_status": "in_progress",
            "sources": [{"id": "src-1", "revision": 1, "ref": "sources/sample.txt", "content_hash": hashlib.sha256(source_bytes).hexdigest(), "uses": [], "origin": {"filename": "sample.txt"}}],
            "artifacts": [], "semantic_ref": "semantic.json",
            "checks": [
                {"id": "CHK-PASS", "target": ref("claim-1"), "status": "pass", "method": "sample cross-check", "scope": "Three records in one unit.", "detail_ref": "checks/pass.md"},
                {"id": "CHK-DIFFERENT-SCOPE", "target": ref("claim-1"), "status": "fail", "method": "broader-period comparison", "scope": "A broader period outside the sample.", "detail_ref": "checks/scope.md"}
            ]
        }
        (run / "run.json").write_text(json.dumps(run_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return run

    def test_review_preserves_scope_dispositions_and_does_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.make_run(Path(tmp))
            before = {p.relative_to(run): hashlib.sha256(p.read_bytes()).hexdigest() for p in run.rglob("*") if p.is_file()}
            snapshot = Snapshot(run)
            report = __import__("discovery_review").build_report(snapshot, [("claim-1", 1)])
            claim = report["claims"][0]
            self.assertIn("not a full-year", claim["verification_scope"])
            self.assertEqual("different_scope", claim["verification_dispositions"][0]["disposition"])
            self.assertEqual({"CHK-PASS", "CHK-DIFFERENT-SCOPE"}, {c["check_id"] for c in claim["checks"]})
            self.assertTrue(any("反面材料/异议引用" in flag for flag in report["review_prompts"]["claim-1@1"]))
            after = {p.relative_to(run): hashlib.sha256(p.read_bytes()).hexdigest() for p in run.rglob("*") if p.is_file()}
            self.assertEqual(before, after)

    def test_cli_markdown_and_json_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.make_run(Path(tmp))
            md = subprocess.run([sys.executable, str(SCRIPT), str(run), "--ref", "claim-1@1"], capture_output=True, encoding="utf-8")
            self.assertEqual(0, md.returncode, md.stderr)
            self.assertIn("核验范围", md.stdout)
            self.assertIn("核验冲突处置", md.stdout)
            self.assertIn("Within the reviewed sample only.", md.stdout)
            self.assertIn("Is the sample representative?", md.stdout)
            js = subprocess.run([sys.executable, str(SCRIPT), str(run), "--format", "json"], capture_output=True, encoding="utf-8")
            self.assertEqual(0, js.returncode, js.stderr)
            parsed = json.loads(js.stdout)
            self.assertEqual("bd-proof-carrying-review/1", parsed["report_type"])

    def test_cli_rejects_missing_exact_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.make_run(Path(tmp))
            result = subprocess.run([sys.executable, str(SCRIPT), str(run), "--ref", "claim-1@9"], capture_output=True, encoding="utf-8")
            self.assertEqual(1, result.returncode)
            self.assertIn("exact object version is absent", result.stderr)


if __name__ == "__main__":
    unittest.main()
