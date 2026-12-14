"""Bounded single-item controls must explain rejection without becoming a new solution path."""

import hashlib
import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src" / "shared/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src" / "how-to-report/scripts"))

import presentation_auto_layout as solver
import presentation_layout_diagnosis as diagnosis
from test_auto_layout_solver import _document, _page


def _tight(name="a"):
    page = _page(name)
    left, right = page["blocks"][1]["items"]
    for stage in left["stages"]:
        stage["subtitle"] = "完成抽样后核验相关票据的准确性"
    for item in right["items"]:
        item["note"] = "核查入库记录的有效性"
        item["label"] += "待确认采购订单物料数量及单价"
    return page


def _units(name="a"):
    page = _page(name)
    page["blocks"][1]["items"][0] = {
        "id": name + "-counts",
        "block": "ft_chart",
        "focus_role": "context",
        "heading": "库存分组",
        "asset": "chart.gridplot",
        "data": {
            "categories": ["A", "B", "C", "D"],
            "series": [{"name": "数量", "values": [150, 240, 180, 330]}],
        },
        "options": {},
    }
    return page


def _is_probe(page):
    return not any(b["block"] in {"stack", "split"} for b in page["blocks"])


class AutoLayoutDiagnosisTests(unittest.TestCase):
    def rejected(self, doc, **options):
        before = deepcopy(doc)
        with self.assertRaisesRegex(solver.AutoLayoutError, "no eligible auto_layout candidate") as exc:
            solver.solve_auto_layout(doc, **options)
        report = exc.exception.report
        self.assertEqual(before, doc)
        self.assertFalse(report["valid"])
        self.assertNotIn("author_sha256", report)
        self.assertEqual(report["measured"], sum(p["measured"] for p in report["pages"]))
        self.assertEqual(
            report["diagnostic_preflights"],
            sum(p.get("diagnosis", {}).get("preflights", 0) for p in report["pages"]),
        )
        for page in report["pages"]:
            self.assertEqual(page["choice"] is None, "diagnosis" in page)
            self.assertEqual(page["measured"] + page["cache_hits"], len(page["trials"]))
            self.assertLessEqual(page.get("diagnosis", {}).get("preflights", 0), 2)
        return report

    def test_success_still_has_one_whole_document_verification_and_no_controls(self):
        with patch.object(solver, "preflight_document", wraps=solver.preflight_document) as calls:
            _, report = solver.solve_auto_layout(_document(_page("a")))
        self.assertEqual(calls.call_count, report["measured"] + 1)
        self.assertNotIn("page_ids", calls.call_args.kwargs)
        self.assertNotIn("diagnostic_preflights", report)
        self.assertNotIn("diagnosis", report["pages"][0])

    def test_control_results_do_not_authorize_output_or_cached_rejection(self):
        doc = _document(_tight())
        prior = self.rejected(doc)
        page = prior["pages"][0]
        note = page["diagnosis"]
        self.assertEqual(note["outcome"], "both_fit")
        self.assertEqual(note["first_step"]["code"], "observed_pair_copy_over_limit")
        self.assertGreater(note["paired_copy"]["minimum_observed_chars"], 200)
        self.assertLess(page["copy_floor"]["required_label_chars"], 200)
        self.assertTrue(all(c["valid"] and "proof" not in c for c in note["controls"]))
        expected = deepcopy(note)
        note["controls"].append({"valid": True, "index": 2, "proof": "untrusted"})
        with patch.object(solver, "preflight_document", wraps=solver.preflight_document) as calls:
            warm = self.rejected(doc, prior=prior)
        self.assertGreater(warm["cache_hits"], 0)
        self.assertEqual(calls.call_count, warm["measured"] + 2)
        self.assertEqual(warm["pages"][0]["diagnosis"], expected)
        self.assertEqual(warm["pages"][0]["next_actions"], page["next_actions"])

    def test_keep_order_roles_anchors_and_extra_flow_once_after_all_pages(self):
        page = _tight()
        head, pair, foot = page["blocks"]
        pre = {"id": "pre", "block": "callout_banner", "text": "样本范围"}
        post = {"id": "post", "block": "callout_banner", "text": "后续安排"}
        page["blocks"] = [head, pre, pair, post, foot]
        doc = _document(page, _page("good"), _units("b"))
        calls = []
        preflight = solver.preflight_document

        def capture(draft, **kw):
            active = next(p for p in draft["pages"] if p["id"] == kw["page_ids"][0])
            calls.append(deepcopy(active))
            return preflight(draft, **kw)

        with patch.object(solver, "preflight_document", side_effect=capture):
            report = self.rejected(doc)
        a, good, b = report["pages"]
        self.assertIsNotNone(good["choice"])
        self.assertTrue(all(not _is_probe(p) for p in calls[: report["measured"]]))
        self.assertEqual([p["id"] for p in calls[report["measured"] :]], ["a", "a", "b", "b"])
        self.assertEqual(calls[-4], dict(page, blocks=[head, pre, pair["items"][0], foot]))
        self.assertEqual(calls[-3], dict(page, blocks=[head, pair["items"][1], post, foot]))
        self.assertEqual([t["flow_ids"] for t in a["diagnosis"]["controls"]], [["pre"], ["post"]])
        self.assertEqual(a["diagnosis"]["first_step"]["code"], "no_joint_fit_found")
        self.assertEqual(b["diagnosis"]["first_step"]["item_ids"], ["b-counts"])
        for failed in (a, b):
            self.assertEqual(failed["diagnosis"]["scope_check"], "matched_search")

    def test_relations_and_strict_fact_usage_prevent_unsafe_controls(self):
        doc = _document(_tight(), _page("b"))
        doc["relations"] = [{"id": "ab", "from": "a", "to": "b", "type": "sequence"}]
        note = self.rejected(doc)["pages"][0]["diagnosis"]
        self.assertIn("relations", note["unavailable"])
        self.assertEqual(
            (note["preflights"], note["outcome"], note["first_step"]["code"]),
            (0, "unresolved", "insufficient_evidence"),
        )
        page = _units()
        page["blocks"][1]["items"][1]["items"][0]["note"] = "{{fact:review}}"
        strict = _document(page)
        strict["facts"] = {"review": {"value": "签收登记待确认"}}
        note = self.rejected(strict)["pages"][0]["diagnosis"]
        self.assertEqual((note["preflights"], note["outcome"]), (1, "unresolved"))
        self.assertEqual(note["controls"][0]["unavailable"], "isolation_changes_fact_bindings")
        self.assertTrue(note["controls"][1]["valid"])
        self.assertEqual(note["first_step"]["item_ids"], [])

    def test_unit_error_and_unverified_evidence_are_never_fixed_by_reflow(self):
        note = self.rejected(_document(_units()))["pages"][0]["diagnosis"]
        self.assertEqual(note["outcome"], "one_fit")
        self.assertEqual(note["first_step"]["code"], "symbol_count_domain")
        self.assertIn("without_rounding", note["first_step"]["action"])
        self.assertNotIn("action", note["controls"][0])
        bad = _document(_units())
        bad["pages"][0]["blocks"][0]["takeaway"] = "{{fact:missing}}"
        with self.assertRaises(solver.AutoLayoutError) as failed:
            solver.solve_auto_layout(bad)
        self.assertEqual(failed.exception.report["code"], "source_or_fact")
        self.assertEqual(failed.exception.report["measured"], 0)

    def test_repetition_is_a_literal_prose_hint_within_one_list_only(self):
        prose = "本批入库数量仍需核验"
        group = {
            "items": [
                {"id": "a", "block": "evidence_table", "notes": [prose, prose], "rows": [[prose], [prose]]},
                {
                    "id": "b",
                    "block": "status_track",
                    "callout": {"lines": [prose, "待核", "待核", "{{fact:customer}}", "{{fact:customer}}"]},
                    "items": [{"source_ref": s, "note": prose} for s in ("x", "y")],
                    "metadata": {"lines": [prose, prose]},
                },
            ]
        }
        self.assertEqual(diagnosis._repeat_hints(group), [{"field": "a.notes", "indices": [0, 1]}])
        page = _tight()
        page["blocks"][1]["items"][1]["callout"] = {"title": "核验", "lines": [prose, prose]}
        plan = self.rejected(_document(page))["pages"][0]
        note = plan["diagnosis"]
        self.assertEqual(note["first_step"]["code"], "required_copy_over_limit")
        self.assertEqual(note["first_step"]["minimum_excess"], plan["copy_floor"]["required_label_chars"] - 200)
        self.assertEqual(
            note["repeated_prose_for_review_only"], [{"field": "a-track.callout.lines", "indices": [0, 1]}]
        )

    def test_unverified_source_and_stale_receipt_take_precedence_over_pair_reflow(self):
        doc = _document(_tight())
        doc["sources"] = [{"id": "ledger", "revision": 1}]
        note = self.rejected(doc)["pages"][0]["diagnosis"]
        self.assertEqual((note["first_step"]["code"], note["unverified_sources"]), ("evidence", 1))
        with TemporaryDirectory() as folder:
            source = Path(folder) / "ledger.txt"
            source.write_bytes(b"changed")
            doc["sources"][0]["binding"] = {"kind": "local", "ref": source.name, "sha256": "0" * 64}
            note = self.rejected(doc, source_root=Path(folder))["pages"][0]["diagnosis"]
        self.assertEqual(note["unavailable"], "source_or_fact")
        self.assertEqual(
            (note["preflights"], note["outcome"], note["first_step"]["code"]), (0, "unresolved", "evidence")
        )

    def test_pair_copy_at_boundary_requires_complete_measured_fields(self):
        doc = _document(_page("a"))
        for count, lost, expected in (
            (200, [], "no_joint_fit_found"),
            (201, ["truncated"], "no_joint_fit_found"),
            (201, [], "observed_pair_copy_over_limit"),
        ):
            with self.subTest(count=count, lost=lost):
                trial = {
                    "code": "non_native",
                    "layer": "editability",
                    "metrics": {"missing_fields": [], "ellipsis": lost, "rendered_svg_chars": count},
                }
                plan = {"trials": [trial], "copy_floor": {"minimum_excess": 0, "limit": 200}}
                note: dict = {"outcome": "both_fit", "controls": [{"valid": True}, {"valid": True}]}
                with patch.object(diagnosis, "_controls"):
                    diagnosis.diagnose_failure(doc, doc, [], 0, 1, plan, "", {}, note)
                self.assertEqual(note["first_step"]["code"], expected)
                self.assertEqual(note["paired_copy"]["complete"], int(not lost))

    def test_capacity_and_editability_use_control_evidence_before_reviewing_a_split(self):
        generic = {
            "valid": False,
            "layer": "capacity",
            "code": "slot_capacity",
            "item_id": "a",
            "flow_ids": ["pre"],
            "action": "reflow",
        }
        vector = {
            "valid": False,
            "layer": "editability",
            "code": "non_native",
            "item_id": "b",
            "flow_ids": [],
            "action": "use_native_editable_components",
        }
        plan = {"trials": [generic], "copy_floor": {"minimum_excess": 0}}
        for other, expected in (({"valid": True}, generic), (vector, vector)):
            step = diagnosis._first_step(
                plan, {"controls": [generic, other], "outcome": "neither_fit" if other is vector else "one_fit"}
            )
            self.assertEqual(step["code"], "single_control_rejected")
            self.assertEqual(step["blocker"], expected["code"])
            self.assertEqual(step["flow_ids"], expected["flow_ids"])

    def test_early_expansion_failures_do_not_create_a_fictitious_search_scope(self):
        preflight = solver.preflight_document

        def early(draft, **kw):
            if _is_probe(draft["pages"][0]):
                return preflight(draft, **kw)
            raise ValueError("container cannot contain its children")

        with patch.object(solver, "preflight_document", side_effect=early):
            page = self.rejected(_document(_page("a")))["pages"][0]
        self.assertNotIn("scope", page)
        self.assertFalse(any("proof" in t for t in page["trials"]))
        self.assertEqual(page["diagnosis"]["scope_check"], "matched_controls_only")

    def test_probe_drift_and_errors_preserve_the_original_search_error(self):
        doc = _document(_tight())
        baseline = self.rejected(doc)["pages"][0]
        baseline.pop("diagnosis")
        preflight = solver.preflight_document

        def altered(draft, **kw):
            if not _is_probe(draft["pages"][0]):
                return preflight(draft, **kw)
            if mode == "fault":
                raise RuntimeError("observer stopped")
            result = preflight(draft, **kw)
            result[mode] = "drift"
            return result

        for mode in ("tokens_sha256", "source_bindings", "fault"):
            with self.subTest(mode=mode), patch.object(solver, "preflight_document", side_effect=altered):
                page = self.rejected(doc)["pages"][0]
                note = page.pop("diagnosis")
                self.assertEqual(page, baseline)
                self.assertEqual((note["outcome"], note["preflights"]), ("unresolved", 1))
                if mode == "fault":
                    self.assertEqual(note["error"], {"kind": "RuntimeError", "reason": "observer stopped"})
                else:
                    self.assertEqual(note["first_step"]["code"], "evidence")
                    self.assertEqual(note["scope_check"], "changed")
        with patch.dict(sys.modules, {"presentation_layout_diagnosis": None}):
            note = self.rejected(doc)["pages"][0]["diagnosis"]
        self.assertEqual((note["error"]["kind"], note["preflights"]), ("ModuleNotFoundError", 0))

    def test_draft_cli_preserves_source_and_only_writes_the_failure_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            ledger = root / "ledger.txt"
            ledger.write_bytes(b"counts: 150 240 180 330\n")
            doc = _document(_units())
            doc["sources"] = [
                {
                    "id": "ledger",
                    "revision": 1,
                    "binding": {
                        "kind": "local",
                        "ref": ledger.name,
                        "sha256": hashlib.sha256(ledger.read_bytes()).hexdigest(),
                    },
                }
            ]
            (root / "intent.json").write_text(json.dumps(doc), encoding="utf8")
            cli = Path(solver.__file__).with_name("report_engine.py")
            cp = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(cli),
                    "draft",
                    "--auto-layout",
                    "intent.json",
                    "--output",
                    "author.json",
                    "--report",
                    "report.json",
                ],
                cwd=root,
                capture_output=True,
                encoding="utf8",
                check=False,
            )
            self.assertEqual(cp.returncode, 1, cp.stdout)
            self.assertIn("no eligible", json.loads(cp.stderr)["error"])
            self.assertFalse((root / "author.json").exists())
            self.assertEqual(json.loads((root / "intent.json").read_text("utf8")), doc)
            report = json.loads((root / "report.json").read_text("utf8"))
            self.assertFalse(report["valid"])
            self.assertEqual(report["diagnostic_preflights"], 2)
            self.assertEqual(report["pages"][0]["diagnosis"]["first_step"]["code"], "symbol_count_domain")


if __name__ == "__main__":
    unittest.main()
