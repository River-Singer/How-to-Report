"""Real structural lowering, registered identity and downloadable requests."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src/how-to-report"
sys.path[:0] = [str(OWN / "scripts"), str(PROJECT / "skill-src/shared/scripts")]
from report_ppt import read_json, fingerprint, DEFAULT_TEMPLATE
from presentation_wireframes import compose_wireframe_document, validate_definition, definitions, lower_source
from presentation_registration import lock_document
from presentation_preflight import preflight_document
from presentation_compiler import build_project
from presentation_library import library


class WireframeTests(unittest.TestCase):
    def setUp(self):
        self.request = read_json(OWN / "assets/design-system/examples/wireframes.json")
        self.request["pages"] = self.request["pages"][:1]
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_real_build_and_fact_remeasure(self):
        self.request["facts"] = {"body": {"value": "Short statement."}}
        self.request["pages"][0]["bindings"]["left"]["element"]["text"] = {"ref": "body"}
        author, report = compose_wireframe_document(self.request)
        locked = lock_document(author)
        before = preflight_document(locked)
        locked["facts"]["body"]["value"] = "Measured text with actual conditions. " * 7
        receipt = build_project(locked, self.root / "build", geometry_policy="computed")
        self.assertEqual(receipt["production_inputs"][0]["asset"]["kind"], "wireframe")
        solved = read_json(self.root / "build" / receipt["pages"][0]["layout"]["report_ref"])
        self.assertNotEqual(before["pages"][0]["layout"], solved["report"])
        svg = (self.root / "build" / receipt["pages"][0]["svg"]).read_text(encoding="utf-8")
        self.assertIn("Measured", svg)
        self.assertEqual(report["pages"][0]["slots"]["left"], "page-1-left")

    def test_task_local_source_is_self_contained_and_tampering_refused(self):
        definition = deepcopy(definitions()[self.request["pages"][0]["wireframe"]])
        definition["id"] = "private.structure"
        self.request["pages"][0]["wireframe"] = definition
        author, _ = compose_wireframe_document(self.request)
        locked = lock_document(author)
        self.assertEqual(locked["pages"][0]["wireframe_source"]["mode"], "task-local")
        with patch("presentation_wireframes.definitions", return_value={}):
            self.assertTrue(preflight_document(locked)["valid"])
        for change in ("layout", "binding", "hash", "ambiguous"):
            bad = deepcopy(locked)
            page = bad["pages"][0]
            if change == "layout": page["layout"]["gap"] += 1
            elif change == "binding": page["wireframe_source"]["bindings"]["left"]["element"]["text"] = "Changed"
            elif change == "hash": page["wireframe_source"]["definition_sha256"] = "0" * 64
            else: page["grid_source"] = {}
            with self.subTest(change=change), self.assertRaises(ValueError):
                build_project(bad, self.root / change, geometry_policy="computed")
            self.assertFalse((self.root / change).exists())
        changed = deepcopy(locked)
        changed["pages"][0]["layout"]["gap"] += 1
        del changed["pages"][0]["registration"]
        self.assertEqual(preflight_document(changed)["production_inputs"][0]["mode"], "custom")

    def test_optional_column_omission_and_invalid_grid_omission(self):
        del self.request["pages"][0]["bindings"]["scope"]
        author, report = compose_wireframe_document(self.request)
        self.assertNotIn("scope", report["pages"][0]["slots"])
        self.assertEqual(report["pages"][0]["omitted_slots"], ["scope"])
        self.assertEqual(report["pages"][0]["omitted_relationship_ids"], ["scope-for-groups"])
        self.assertEqual(len(author["pages"][0]["layout"]["children"]), 2)
        source = deepcopy(author["pages"][0]["wireframe_source"])
        source["mode"] = "task-local"
        source["definition"]["layout"]["type"] = "row"
        source["definition_sha256"] = fingerprint(source["definition"])
        with self.assertRaisesRegex(ValueError, "outside column"):
            lower_source(source, "p")

    def test_bounded_structure_rejects_styles_coordinates_unknowns_and_bad_versions(self):
        original = definitions()[self.request["pages"][0]["wireframe"]]
        for field, value in [("frame", [0, 0, 12, 12]), ("surface", {"fill": "red"}), ("row_span", 2), ("gap", float("nan")), ("gap", True), ("font_size", 12), ("path", "M0 0")]:
            bad = deepcopy(original); bad["layout"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError): validate_definition(bad)
        for value in ([], {}, None, True, "99"):
            bad = deepcopy(original); bad["wireframe_version"] = value
            with self.subTest(version=value), self.assertRaises(ValueError): validate_definition(bad)
        bad = deepcopy(original); bad["layout"]["children"].append(bad["layout"])
        with self.assertRaises(ValueError): validate_definition(bad)
        for change in ("unknown", "missing", "geometry", "both"):
            bad = deepcopy(self.request); bindings = bad["pages"][0]["bindings"]
            if change == "unknown": bindings["unknown"] = deepcopy(bindings["left"])
            elif change == "missing": del bindings["left"]
            elif change == "geometry": bindings["left"]["element"]["frame"] = [0, 0, 5, 5]
            else: bindings["left"]["layout"] = {}
            with self.subTest(change=change), self.assertRaises(ValueError): compose_wireframe_document(bad)

    def test_builtin_identity_and_mid_build_dependency_change(self):
        author, _ = compose_wireframe_document(self.request); locked = lock_document(author)
        modified = deepcopy(definitions()); modified[self.request["pages"][0]["wireframe"]]["layout"]["gap"] += 1
        with patch("presentation_wireframes.definitions", return_value=modified), self.assertRaisesRegex(ValueError, "changed"):
            preflight_document(locked)
        import presentation_registration as registration
        actual = registration._IdentityScope
        class ChangingScope(actual):
            count = 0
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                ChangingScope.count += 1
                if ChangingScope.count > 1: self.digest = "f" * 64
        with patch.object(registration, "_IdentityScope", ChangingScope), self.assertRaisesRegex(ValueError, "changed"):
            build_project(locked, self.root / "race", geometry_policy="computed")
        self.assertFalse((self.root / "race").exists())

    def test_palette_separation_and_qm_real_nodes(self):
        self.request["pages"][0]["design_brief"] = {"version": "0.1", "audience_move": "Understand the condition", "messages": [{"node_id": "page-1-left", "claim_kind": "hypothesis", "preserve_node_ids": ["page-1-scope"]}]}
        self.request["brief"]["message_architecture"] = {"version": "0.1", "communication_intent": ["Explain"], "audience_outcome": "Understand", "top_level_messages": [{"page_id": "page-1", "node_id": "page-1-left"}]}
        first, _ = compose_wireframe_document(self.request)
        self.request["brief"]["palette_id"] = "classic"
        second, _ = compose_wireframe_document(self.request)
        self.assertEqual(first["pages"][0]["wireframe_source"], second["pages"][0]["wireframe_source"])
        receipt = build_project(lock_document(second), self.root / "qm", geometry_policy="computed")
        diag = read_json(self.root / "qm/content-diagnostics.json")
        self.assertIn("message_architecture", diag)
        self.assertEqual(receipt["production_inputs"][0]["wireframe"]["reading_order"][-1], "page-1-scope")
        del self.request["pages"][0]["bindings"]["scope"]
        with self.assertRaises(ValueError): compose_wireframe_document(self.request)

    def test_unified_discovery_and_storybook_download_runs(self):
        from presentation_storybook import _builtin_records, _component_previews, build_storybook
        records = list(_builtin_records(DEFAULT_TEMPLATE))
        self.assertEqual(len({r["id"] for r in records}), len(records))
        self.assertEqual(len([r for r in records if r["kind"] == "palette"]), 1)
        for layer in ("wireframe", "component", "visual-reference", "design-token"):
            found = library(layer=layer, limit=10)
            self.assertGreater(found["total"], 0)
            self.assertTrue(all(r["asset_layer"] == layer for r in found["items"]))
        with self.assertRaises(ValueError): library(layer="new")
        wireframes = [r for r in records if r["kind"] == "wireframe"]
        _component_previews(wireframes, self.root / "previews", DEFAULT_TEMPLATE)
        build_storybook(None, self.root / "site", include_builtin=False, extra_records=wireframes)
        index = (self.root / "site/data/index.js").read_text(encoding="utf-8")
        self.assertIn('"asset_layer":"wireframe"', index)
        request = self.root / "download.json"
        request.write_text(json.dumps(wireframes[0]["invocation"]["request"]), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", str(OWN / "scripts/report_engine.py"), "wireframe-compose", "--input", str(request), "--output", str(self.root / "author.json"), "--report", str(self.root / "report.json")], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertTrue(preflight_document(lock_document(read_json(self.root / "author.json")))["valid"])

    def test_task_local_grid_and_cli_refusal_preserve_input(self):
        definition = deepcopy(definitions()[self.request["pages"][0]["wireframe"]])
        definition["id"] = "local.grid"
        peers = definition["layout"]["children"][1]
        peers.update(type="grid", columns=[{"fr": 1}, {"fr": 1}])
        self.request["pages"][0]["wireframe"] = definition
        author, _ = compose_wireframe_document(self.request)
        self.assertTrue(preflight_document(lock_document(author))["valid"])
        self.request["pages"][0]["bindings"]["left"]["element"]["x"] = 20
        request = self.root / "invalid.json"
        raw = json.dumps(self.request).encode(); request.write_bytes(raw)
        out, report = self.root / "author.json", self.root / "report.json"
        result = subprocess.run([sys.executable, "-B", str(OWN / "scripts/report_engine.py"), "wireframe-compose", "--input", str(request), "--output", str(out), "--report", str(report)], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertFalse(out.exists()); self.assertFalse(report.exists())
        self.assertEqual(request.read_bytes(), raw)


if __name__ == "__main__": unittest.main()
