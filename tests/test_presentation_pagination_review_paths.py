"""Normal CLI regressions for page-boundary review and relocated source snapshots."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_presentation_pagination import request

PROJECT = Path(__file__).resolve().parents[1]
SKILL = PROJECT / "skill-src/how-to-report"
ENGINE = SKILL / "scripts/report_engine.py"


class PaginationCrossLayerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def cli(self, *args, success=True):
        proc = subprocess.run([sys.executable, "-X", "utf8", "-B", str(ENGINE), *map(str, args)],
                              cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode == 0, success, proc.stderr + proc.stdout)
        return json.loads(proc.stdout if success else proc.stderr)

    def test_nonadjacent_rejection_constrains_consecutive_superset_at_build(self):
        value = request(lines=1)
        opinion = {"group_ids": ["group-0", "group-2"], "basis": "claim",
                   "reason": "要求与已执行的结果须分开呈现。"}
        value["notes"] = "保留发言前提"
        for decision, expected in (("accept",1), ("pending",2), ("reject",2)):
            with self.subTest(decision=decision):
                value["constraints"]["nonadjacent_reviews"] = [{**opinion, "decision": decision}]
                path = self.root / (decision+".json")
                path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
                out = self.root / decision
                self.cli("build","--input",path,"--output",out,"--geometry-policy","computed")
                review = json.loads((out/"pagination-review.json").read_bytes())
                three = next(i for i in review["search"]["intervals"] if len(i["group_ids"])==3)
                self.assertEqual(review["actual_page_count"],expected)
                self.assertIn("pass",{c["status"] for c in three["candidates"]})
                self.assertEqual(three["review_state"],{"pending":"pending","reject":"rejected","accept":"no_review_record"}[decision])
                self.assertEqual(review["independent_review"],"not_verified")
                for note in (out/"notes").glob("[0-9]*.md"):
                    self.assertIn(value["notes"], note.read_text(encoding="utf-8"))
                if decision=="pending":
                    self.assertFalse(review["search"]["optimal_within_declared_constraints"])

    def test_stored_request_replays_after_lock_with_relative_evidence_and_assets_elsewhere(self):
        original = self.root/"inputs"
        original.mkdir()
        saved = self.root/"saved"
        saved.mkdir()
        assets = self.root/"assets"
        assets.mkdir()
        evidence = original/"scope.txt"
        evidence.write_text("One pilot only", encoding="utf-8")
        binding = {"kind":"local","ref":"scope.txt","sha256":hashlib.sha256(evidence.read_bytes()).hexdigest()}
        source = {"id":"pilot","revision":1,"binding":binding}
        example = SKILL/"assets/design-system/examples/pagination-composition.json"
        value = json.loads(example.read_bytes())
        value["sources"] = [source]
        value["notes"] = "Scope: one pilot only."
        req = original/"request.json"
        req.write_text(json.dumps(value), encoding="utf-8")
        before = req.read_bytes()
        produced = self.cli("paginate","--input",req,"--output",saved/"author.json","--report",saved/"search.json",
                            "--profile","report-14pt","--assets",assets)
        result = json.loads((saved/"author.json").read_bytes())
        self.assertEqual(result["sources"], result["pagination_source"]["request"]["sources"])
        self.assertEqual(Path(result["sources"][0]["binding"]["ref"]), evidence)
        self.assertEqual(produced["asset_root"],str(assets))
        self.assertEqual(before, req.read_bytes())
        self.cli("production-lock","--input",saved/"author.json","--output",saved/"locked.json")
        out = self.root/"built"
        info = self.cli("build","--input",saved/"locked.json","--output",out,"--geometry-policy","computed","--assets",assets)
        self.assertEqual(info["pagination_review"]["input_mode"],"saved_selection_replayed_at_build")
        self.assertTrue(info["pagination_review"]["search_performed"])
        self.assertEqual(len(info["asset_usage"]["template_designs"]),2)
        self.assertIn("lollipop", " ".join(info["asset_usage"]["chart_assets"]))
        self.assertEqual(info["page_count"],1)
        self.assertIn(value["notes"], next((out/"notes").glob("[0-9]*.md")).read_text(encoding="utf-8"))
        evidence.write_text("Changed evidence",encoding="utf-8")
        bad = self.root/"stale"
        self.cli("build","--input",saved/"locked.json","--output",bad,"--geometry-policy","computed","--assets",assets,success=False)
        self.assertFalse(bad.exists())
