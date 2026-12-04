"""Synthetic BD -> two rendered designs and evidence-return invariants."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SKILL = PROJECT / "skill-src/how-to-report"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
from audience_readback import inspect_readback
from presentation_compiler import build_project
from presentation_document import validate_document
from presentation_message_contract import resolve_message_contract
from presentation_sources import SourceSnapshot


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return {"path": path.name, "sha256": digest(path)}


class AudienceHandoffTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def prepare(self):
        folder = self.root / "example"
        runpy.run_path(str(SKILL / "references/examples/audience-handoff.py"))["prepare"](folder)
        return folder

    def test_same_sources_change_order_and_use_actual_design(self):
        folder = self.prepare()
        captures = []
        for name, variant in (("operations", "rows-3"), ("procurement", "columns-3")):
            doc = json.loads((folder / (name + ".json")).read_bytes())
            build = folder / name
            receipt = build_project(doc, build, source_root=folder, geometry_policy="computed")
            diag = json.loads((build / "content-diagnostics.json").read_bytes())["pages"][0]["message_contract"]
            handoff = diag["audience_handoff"]
            self.assertEqual(handoff["actual_design"]["template_designs"], {"design.parallel/" + variant: 1})
            source = receipt["pages"][0]["template_design_sources"][0]
            self.assertEqual(source["evidence"], "replayed-measured-layout")
            fields = {s["object_id"] for s in source["field_targets"] if s["observed"]}
            self.assertTrue({d["node_id"] for d in [handoff["claim"], *handoff["disclosures"]]} <= fields)
            self.assertEqual(handoff["claim"]["template_fields"],
                             [{"design": source["id"], "instance": source["node_id"], "field": "title"}])
            self.assertEqual(handoff["semantic_quality"], "not_assessed")
            captures.append(handoff)
        def evidence(h):
            return {i["role"]: (i["refs"], i["text_sha256"]) for i in h["disclosures"]}
        first, second = captures
        self.assertNotEqual(first["audience"], second["audience"])
        self.assertNotEqual(first["page_job"], second["page_job"])
        self.assertNotEqual([i["role"] for i in first["disclosures"]], [i["role"] for i in second["disclosures"]])
        self.assertEqual(first["claim"]["refs"], second["claim"]["refs"])
        self.assertEqual(first["claim"]["text_sha256"], second["claim"]["text_sha256"])
        self.assertEqual(evidence(first), evidence(second))

    def test_missing_wrong_kind_or_unverified_disclosure_fails(self):
        folder = self.prepare()
        original = json.loads((folder / "operations.json").read_bytes())
        for role in ("qualifier", "counterevidence", "alternative", "open_question"):
            doc = deepcopy(original)
            handoff = doc["pages"][0]["design_brief"]["audience_handoff"]
            handoff["disclosures"] = [d for d in handoff["disclosures"] if d["role"] != role]
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "missing source disclosure"):
                resolve_message_contract(doc, SourceSnapshot(doc, folder), {})
        doc = deepcopy(original)
        brief = doc["pages"][0]["design_brief"]
        next(d for d in brief["audience_handoff"]["disclosures"] if d["role"] == "alternative")["role"] = "confirmed_context"
        with self.assertRaisesRegex(ValueError, "claim_kind=fact"):
            validate_document(doc)
        doc = deepcopy(original)
        doc["sources"].append({"id": "bare", "revision": 1})
        brief = doc["pages"][0]["design_brief"]
        rule = next(d for d in brief["audience_handoff"]["disclosures"] if d["role"] == "rule")
        msg = next(m for m in brief["messages"] if m["node_id"] == rule["node_id"])
        del msg["semantic_ref"], msg["wording"]
        msg["evidence_refs"] = [{"source_ref": {"id": "bare", "revision": 1}}]
        target = folder / "bare-source-build"
        with self.assertRaisesRegex(ValueError, "byte-verified"):
            build_project(doc, target, source_root=folder, geometry_policy="computed")
        self.assertFalse(target.exists())

    def test_readback_requires_real_returned_scoped_files(self):
        material = save(self.root / "material.json", {"text": "甲站八次有六次达标"})
        context = save(self.root / "confirmed.json", {"source": "fixture", "scope": "会议可要求补取记录"})
        request = {"version": "0.1", "audience": "采购", "decision_task": "决定是否追加核查",
                   "material": material, "context": [{"evidence": context, "confirmed_by": "合成夹具"}], "responses": []}
        path = self.root / "review.json"
        save(path, request)
        self.assertTrue(all(s["status"] == "not_recorded" for s in inspect_readback(path)["stages"]))
        previous = None
        for stage, result in (("material_only", "只看到样本"), ("confirmed_context", "本场有权追加核查"), ("decision_rehearsal", "请求两份超时工单")):
            response = {"stage": stage, "reader": "synthetic", "reader_kind": "fixture",
                        "audience": request["audience"], "decision_task": request["decision_task"], "material_sha256": material["sha256"],
                        "context_sha256": [] if previous is None else [context["sha256"]], "prior_response_sha256": previous, "finding": result}
            reference = save(self.root / (stage + ".json"), response)
            request["responses"].append(reference)
            previous = reference["sha256"]
        save(path, request)
        captured = inspect_readback(path)
        self.assertEqual([s["status"] for s in captured["stages"]], ["response_observed"] * 3)
        self.assertEqual(captured["independence"], "not_verified")
        for field, value in [("reader", "different"), ("prior_response_sha256", None), ("material_sha256", "0"*64), ("context_sha256", [])]:
            changed = deepcopy(request)
            changed["responses"][-1] = save(self.root / "different.json", {**response, field: value})
            save(path, changed)
            with self.subTest(field=field), self.assertRaises(ValueError):
                inspect_readback(path)
        swapped = deepcopy(request)
        swapped["responses"].reverse()
        save(path, swapped)
        with self.assertRaisesRegex(ValueError, "reading scope"):
            inspect_readback(path)
        save(path, request)
        (self.root / "material.json").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            inspect_readback(path)


if __name__ == "__main__":
    unittest.main()
