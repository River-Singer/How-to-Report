"""Message contracts bind actual rendered text to exact adopted evidence."""
from copy import deepcopy
import hashlib
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src/how-to-report"
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(OWN / "scripts"))
from presentation_compiler import build_project, _compiler_identity
from presentation_document import validate_document, apply_patch_to_document
from presentation_message_contract import resolve_message_contract
from presentation_sources import SourceSnapshot, run_identity
from presentation_svg import SceneRenderer
from ppt_runtime import _fingerprint


def author():
    return {"schema_version": "0.1", "project_id": "message-fixture", "revision": 1,
            "brief": {"audience": "Reviewers", "message_architecture": {"version": "0.1",
                "communication_intent": ["Explain the observation", "Clarify remaining uncertainty"],
                "audience_outcome": "Know the scope", "top_level_messages": [{"page_id": "p1", "node_id": "title"}],
                "relationship_ids": ["limit-relation"]}}, "sources": [], "facts": {},
            "relations": [{"id": "limit-relation", "type": "qualifies", "from": "limit", "to": "title"}],
            "pages": [{"id": "p1", "kind": "layout", "layout_version": "0.1", "job": "Explain the scoped observation",
                "layout": {"id": "root", "type": "column", "padding": 60, "gap": 20, "children": [
                    {"id": "title", "type": "leaf", "element": {"type": "text", "text": "Observed only in this sample."}},
                    {"id": "limit", "type": "leaf", "element": {"type": "text", "text": "Other sites remain untested."}}]},
                "design_brief": {"version": "0.1", "audience_move": "Understand the sample boundary", "messages": [
                    {"node_id": "title", "claim_kind": "synthesis", "role": "primary", "preserve_node_ids": ["limit"]}]}}]}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class MessageContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="message-contract-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = author()

    def run_source(self, kind="synthesis", selected=False):
        (self.root / "material.txt").write_bytes(b"synthetic source")
        run = {"contract_version": "0.1", "run_id": "run-one", "mode": "analyze-first", "work_status": "in_progress",
            "sources": [{"id": "s", "revision": 1, "ref": "material.txt"}], "artifacts": [], "checks": [], "semantic_ref": "semantic.json"}
        semantic = {"contract_version": "0.1", "run_id": "run-one", "nodes": [
            {"id": "claim", "revision": 1, "kind": kind, "text": "Observed only in this sample.", "uses": [{"id": "s", "revision": 1}]},
            {"id": "outside", "revision": 1, "kind": "finding", "text": "Not adopted"}]}
        refs = [{"id": "claim", "revision": 1}]
        if selected:
            run["version_state"] = {"version": "0.1", "acceptances": [], "selections": [
                {"decision_id": name, "target": {"id": name, "revision": 1}, "reason": "fixture"} for name in ("s", "claim")]}
        write(self.root / "run.json", run)
        write(self.root / "semantic.json", semantic)
        selection = "current" if selected else "frozen"
        identity, _ = run_identity(self.root / "run.json", refs, selection)
        self.data["sources"] = [{"id": "adopted", "revision": 1, "binding": {"kind": "run", "ref": "run.json",
            "run_id": "run-one", "refs": refs, "selection": selection, "sha256": identity["sha256"]}}]
        self.message.update(semantic_ref={"source_ref": {"id": "adopted", "revision": 1}, "target_ref": refs[0]}, wording="verbatim",
            evidence_refs=[{"source_ref": {"id": "adopted", "revision": 1}, "target_ref": {"id": "s", "revision": 1}, "locator": "原始记录"}])
        return run, semantic

    @property
    def message(self):
        return self.data["pages"][0]["design_brief"]["messages"][0]

    def build(self, name="built"):
        target = self.root / name
        receipt = build_project(self.data, target, source_root=self.root, geometry_policy="computed")
        raw = (target / "content-diagnostics.json").read_bytes()
        self.assertEqual(receipt["content_diagnostics"]["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertIn("presentation_message_contract.py", receipt["compiler_files"])
        return receipt, json.loads(raw), target

    def test_actual_output_local_sources_relations_and_fingerprint(self):
        source = self.root / "material.txt"
        source.write_bytes(b"given observations")
        self.data["sources"] = [{"id": "s", "revision": 3, "binding": {"kind": "local", "ref": source.name,
                                    "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}}]
        self.message["evidence_refs"] = [{"source_ref": {"id": "s", "revision": 3}}]
        original = deepcopy(self.data)
        receipt, report, target = self.build()
        observed = report["pages"][0]["message_contract"]["messages"][0]
        self.assertEqual(self.data, original)
        self.assertEqual(observed["text"], "Observed only in this sample.")
        self.assertEqual(observed["preserved"][0]["text"], "Other sites remain untested.")
        self.assertEqual(observed["evidence"][0]["status"], "bytes_verified")
        self.assertEqual(report["message_architecture"]["logic_graph"]["edges"][0]["basis"], "author_declared_relation")
        self.assertEqual(report["semantic_quality"], "not_assessed")
        self.assertEqual(len(receipt["pages"][0]["message_objects"]), 2)
        before = _fingerprint(target)
        (target / "content-diagnostics.json").write_bytes(b"tampered")
        self.assertNotEqual(_fingerprint(target), before)

    def test_verbatim_run_closure_and_actual_text_loss_refusal(self):
        self.run_source(selected=True)
        _, report, _ = self.build()
        observed = report["pages"][0]["message_contract"]["messages"][0]
        self.assertEqual(observed["semantic"]["domain"], "semantic:synthesis")
        self.assertEqual(observed["evidence"][0]["domain"], "source")
        self.data["pages"][0]["layout"]["children"][0]["element"]["text"] = "Observed everywhere."
        with self.assertRaisesRegex(ValueError, "verbatim"):
            self.build("bad")
        self.assertFalse((self.root / "bad").exists())

    def test_adopted_scope_kind_and_source_integrity(self):
        self.run_source()
        snapshot = SourceSnapshot(self.data, self.root)
        for change, error in [(lambda d: d.update(claim_kind="fact"), "kind"),
                              (lambda d: d["semantic_ref"].update(target_ref={"id": "outside", "revision": 1}), "closure"),
                              (lambda d: d["semantic_ref"].update(target_ref={"id": "s", "revision": 1}), "semantic object")]:
            bad = deepcopy(self.data)
            change(bad["pages"][0]["design_brief"]["messages"][0])
            with self.assertRaisesRegex(ValueError, error):
                resolve_message_contract(bad, snapshot, {})
        (self.root / "material.txt").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.build("stale")
        self.assertFalse((self.root / "stale").exists())

    def test_optional_contracts_and_closed_shapes(self):
        for bad_value in (None, [], {}, True, 1, "99.0"):
            for path in ("ma", "db", "kind"):
                bad = deepcopy(self.data)
                if path == "ma": bad["brief"]["message_architecture"]["version"] = bad_value
                elif path == "db": bad["pages"][0]["design_brief"]["version"] = bad_value
                else: bad["pages"][0]["design_brief"]["messages"][0]["claim_kind"] = bad_value
                with self.subTest(path=path, value=bad_value), self.assertRaises(ValueError):
                    validate_document(bad)
        for key in ("core_message", "quality_score", "wireframe_ref"):
            bad = deepcopy(self.data)
            bad["pages"][0]["design_brief"][key] = "unimplemented"
            with self.assertRaises(ValueError): validate_document(bad)
        del self.data["brief"]["message_architecture"]
        validate_document(self.data)
        del self.data["pages"][0]["design_brief"]
        validate_document(self.data)

    def test_missing_empty_hidden_and_rendered_corruption_refused_without_publish(self):
        original = deepcopy(self.data)
        for name, alter in [("missing", lambda e: e.update(id="gone")), ("empty", lambda e: e["element"].update(text="")),
                            ("hidden", lambda e: e["element"].update(opacity=0)),
                            ("decorative", lambda e: e["element"].update(metadata={"decorative": True}))]:
            self.data = deepcopy(original)
            alter(self.data["pages"][0]["layout"]["children"][1])
            with self.subTest(name=name), self.assertRaises(ValueError): self.build(name)
            self.assertFalse((self.root / name).exists())
        self.data = original
        render = SceneRenderer.render
        def corrupt(renderer):
            svg, mapping, assets = render(renderer)
            return svg.replace("Other sites", "All sites"), mapping, assets
        with patch.object(SceneRenderer, "render", corrupt), self.assertRaisesRegex(ValueError, "SVG text"):
            self.build("corrupt")
        self.assertFalse((self.root / "corrupt").exists())

    def test_rich_runs_are_the_consumer_and_hard_breaks_preserved(self):
        self.run_source()
        node = self.data["pages"][0]["layout"]["children"][0]["element"]
        node.update(text="unused shadow", runs=[{"text": "Observed only "}, {"text": "in this sample.", "weight": 700}])
        with self.assertRaisesRegex(ValueError, "mutually exclusive"):
            validate_document(self.data)
        del node["text"]
        self.build()
        node["runs"][1]["text"] = "everywhere."
        with self.assertRaisesRegex(ValueError, "verbatim"): self.build("bad-runs")
        del self.message["semantic_ref"]
        del self.message["wording"]
        node["runs"] = [{"text": "First line\r"}, {"text": "\nSecond line"}]
        _, report, _ = self.build("hard-break")
        self.assertEqual(report["pages"][0]["message_contract"]["messages"][0]["text"], "First line\nSecond line")
        node["runs"] = [{"text": "A scoped observation with ordinary word spacing. " * 8}]
        _, report, _ = self.build("soft-wrap")
        self.assertEqual(report["pages"][0]["message_contract"]["messages"][0]["text"], node["runs"][0]["text"])

    def test_multitopic_transitions_fact_chain_and_same_source_graph(self):
        second = deepcopy(self.data["pages"][0])
        second.update(id="p2")
        second["layout"]["id"] = "root2"
        for leaf in second["layout"]["children"]: leaf["id"] += "2"
        second["design_brief"]["messages"] = [{"node_id": "title2", "claim_kind": "unknown", "role": "primary"}]
        second["design_brief"]["previous_dependency"] = [{"page_id": "p1", "node_id": "title"}]
        self.data["pages"].append(second)
        self.data["pages"][0]["design_brief"]["next_transition"] = {"purpose": "Discuss the remaining gap", "target": {"page_id": "p2", "node_id": "title2"}}
        self.data["brief"]["message_architecture"]["top_level_messages"].append({"page_id": "p2", "node_id": "title2"})
        self.data["facts"] = {"base": {"value": 2}, "total": {"derived": {"op": "sum", "args": ["base"]}}}
        second["layout"]["children"][0]["element"]["text"] = ["Unresolved count: ", {"ref": "total"}]
        _, report, _ = self.build()
        self.assertEqual(len(report["message_architecture"]["top_level_messages"]), 2)
        out = report["pages"][1]["message_contract"]
        self.assertEqual(out["previous_dependency"][0]["text"], "Observed only in this sample.")
        self.assertEqual([f["id"] for f in out["messages"][0]["fact_chain"]], ["base", "total"])
        second["design_brief"]["previous_dependency"][0]["page_id"] = "p2"
        second["design_brief"]["previous_dependency"][0]["node_id"] = "title2"
        with self.assertRaisesRegex(ValueError, "earlier"): validate_document(self.data)

    def test_unused_legacy_source_revision_metadata_stays_compatible(self):
        for index, revision in enumerate(([], {"legacy": "declaration"})):
            self.data = author()
            self.data["sources"] = [{"id": "unused", "revision": revision}]
            self.build(f"opted-in-{index}")
            del self.data["brief"]["message_architecture"]
            del self.data["pages"][0]["design_brief"]
            self.build(f"legacy-{index}")

    def test_nonpainted_preserved_text_is_refused_but_child_fill_override_works(self):
        for index, partial in enumerate((False, True)):
            self.data = author()
            element = self.data["pages"][0]["layout"]["children"][1]["element"]
            if partial:
                del element["text"]
                element["runs"] = [{"text": "Other sites "}, {"text": "remain untested.", "color": "none"}]
            else:
                element["style"] = {"color": "none"}
            original = deepcopy(self.data)
            with self.assertRaisesRegex(ValueError, "nonpainted"):
                self.build(f"no-paint-{index}")
            self.assertFalse((self.root / f"no-paint-{index}").exists())
            self.assertEqual(self.data, original)
        element["style"] = {"color": "none"}
        for run in element["runs"]:
            run["color"] = "#0756B8"
        _, report, _ = self.build("painted-child-override")
        self.assertEqual(report["pages"][0]["message_contract"]["messages"][0]["preserved"][0]["text"],
                         "Other sites remain untested.")

    def test_registered_grid_can_bind_actual_leaves(self):
        from presentation_grid_planner import plan_grid_document
        from presentation_registration import lock_document
        request = json.loads((OWN / "assets/design-system/examples/grid-patterns.json").read_bytes())
        request["pages"] = [request["pages"][1]]
        self.data, _ = plan_grid_document(request)
        self.data = lock_document(self.data)
        page = self.data["pages"][0]
        pending = [page["layout"]]
        while pending:
            leaf = pending.pop()
            if leaf.get("type") == "leaf" and leaf["element"].get("type") == "text": break
            pending.extend(leaf.get("children", []))
        page["design_brief"] = {"version": "0.1", "audience_move": "Read the scoped label", "messages": [{"node_id": leaf["id"], "claim_kind": "fact"}]}
        receipt, report, _ = self.build()
        self.assertEqual(receipt["production_inputs"][0]["mode"], "registered")
        self.assertEqual(report["pages"][0]["message_contract"]["messages"][0]["node_id"], leaf["id"])

    def test_compiler_identity_change_during_build_refuses_publish(self):
        actual = _compiler_identity()
        modified = {**actual, "presentation_message_contract.py": "0" * 64}
        with patch("presentation_compiler._compiler_identity", side_effect=[actual, modified]), self.assertRaisesRegex(ValueError, "dependencies changed"):
            self.build("changed-helper")
        self.assertFalse((self.root / "changed-helper").exists())

    def test_scoped_source_relation_matches_direction_only(self):
        _, semantic = self.run_source()
        limit = {"id": "condition", "revision": 1, "kind": "fact", "text": "Other sites remain untested.",
                 "links": [{"type": "qualifies", "target": {"id": "claim", "revision": 1, "locator": "结论段"}}]}
        semantic["nodes"].append(limit)
        write(self.root / "semantic.json", semantic)
        binding = self.data["sources"][0]["binding"]
        binding["refs"].append({"id": "condition", "revision": 1})
        binding["sha256"] = run_identity(self.root / "run.json", binding["refs"], "frozen")[0]["sha256"]
        self.data["pages"][0]["design_brief"]["messages"].append({"node_id": "limit", "claim_kind": "fact", "semantic_ref": {
            "source_ref": {"id": "adopted", "revision": 1}, "target_ref": {"id": "condition", "revision": 1}}, "wording": "verbatim"})
        _, report, _ = self.build()
        self.assertEqual(report["message_architecture"]["logic_graph"]["edges"][0]["basis"], "matching_source_relation")
        self.data["relations"][0].update({"from": "title", "to": "limit"})
        _, report, _ = self.build("reversed")
        self.assertEqual(report["message_architecture"]["logic_graph"]["edges"][0]["basis"], "author_declared_relation")

    def test_invalid_refs_annotations_relations_and_patch_preserve_original(self):
        self.run_source()
        original = deepcopy(self.data)
        mutations = [
            lambda d: d["pages"][0]["design_brief"]["messages"][0]["semantic_ref"]["source_ref"].update(revision=True),
            lambda d: d["pages"][0]["design_brief"]["messages"][0]["semantic_ref"]["target_ref"].update(revision=[]),
            lambda d: d["pages"][0]["layout"]["children"][0].update(content_ref=None),
            lambda d: d["pages"][0]["layout"]["children"][0].update(source_ref={"id": "adopted", "revision": 9}),
            lambda d: d["relations"][0].update(type="causes"),
            lambda d: d["relations"][0].update({"from": "root"}),
            lambda d: d["brief"]["message_architecture"]["top_level_messages"].append({"page_id": "p1", "node_id": "limit"}),
        ]
        for index, mutation in enumerate(mutations):
            changed = deepcopy(self.data)
            mutation(changed)
            with self.subTest(index=index), self.assertRaises(ValueError):
                resolve_message_contract(changed, SourceSnapshot(self.data, self.root), {})
        with self.assertRaises(ValueError):
            apply_patch_to_document(self.data, [{"op": "replace", "path": "/pages/0/design_brief/version", "value": []}], 1, "bad-contract")
        self.assertEqual(self.data, original)

    def test_contract_edit_invalidates_controller_and_normal_cli_consumes_it(self):
        from presentation_controller import new_control_state, bind_artifact, sync_document
        state = new_control_state(self.data)
        artifact = self.root / "old.pptx"
        artifact.write_bytes(b"synthetic old artifact identity, no Office execution")
        state = bind_artifact(state, artifact)
        changed = apply_patch_to_document(self.data, [{"op": "replace", "path": "/brief/message_architecture/audience_outcome", "value": "Reconsider scope"}], 1, "new-outcome")
        synced = sync_document(state, changed)
        self.assertIsNone(synced["artifact"])
        self.assertEqual(synced["document_revision"], 2)
        path = self.root / "author.json"
        write(path, changed)
        environment = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(OWN / "scripts/report_engine.py"), "build", "--input", str(path),
                                 "--output", str(self.root / "cli"), "--geometry-policy", "computed"], cwd=self.root, env=environment, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        report = json.loads((self.root / "cli/content-diagnostics.json").read_bytes())
        self.assertEqual(report["message_architecture"]["audience_outcome"], "Reconsider scope")


if __name__ == "__main__":
    unittest.main()
