"""An isolated copy estimate may direct review, never reject a page or displace measured evidence."""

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
from test_auto_layout_diagnosis import _is_probe, _tight, _units
from test_auto_layout_solver import _document


def _two_flows(length=7):
    page = _tight()
    head, pair, foot = page["blocks"]
    pre = {"id": "before", "block": "callout_banner", "text": "核查原始记录单"[:length]}
    post = {"id": "after", "block": "callout_banner", "text": "限生产部门本次核验"}
    page["blocks"] = [head, pre, pair, post, foot]
    return page


class AutoLayoutCopyHintTests(unittest.TestCase):
    def rejected(self, doc, **kwargs):
        old = deepcopy(doc)
        with self.assertRaisesRegex(solver.AutoLayoutError, "no eligible") as exc:
            solver.solve_auto_layout(doc, **kwargs)
        self.assertEqual(doc, old)
        report = exc.exception.report
        self.assertFalse(report["valid"])
        self.assertNotIn("author_sha256", report)
        return report

    def test_threshold_shared_text_once_flows_once_and_no_extra_preflight(self):
        for n in (6, 7):
            with self.subTest(n=n), patch.object(solver, "preflight_document", wraps=solver.preflight_document) as run:
                report = self.rejected(_document(_two_flows(n)))
                page = report["pages"][0]
                self.assertEqual(run.call_count, report["measured"] + 2)
                note = page["diagnosis"]
                self.assertEqual(note["first_step"]["code"], "no_joint_fit_found")
                self.assertIsNone(note["paired_copy"]["minimum_observed_chars"])
                self.assertEqual([t["flow_ids"] for t in note["controls"]], [["before"], ["after"]])
                if n == 6:
                    self.assertNotIn("copy_hint", note)
                    continue
                hint = note["copy_hint"]
                self.assertIs(hint["advisory_only"], True)
                self.assertEqual(hint["estimated_combined_chars"], 217)
                self.assertEqual(hint["single_rendered_chars"], [89, 142])
                self.assertEqual(hint["shared_chars"], 14)
                self.assertEqual((hint["limit"], hint["review_margin_chars"]), (200, 16))
                self.assertNotIn("action", hint)
                self.assertEqual(page["copy_floor"]["minimum_excess"], 0)

    def test_prior_advice_is_ignored_and_live_probes_are_still_required(self):
        doc = _document(_two_flows())
        prior = self.rejected(doc)
        original = deepcopy(prior["pages"][0]["diagnosis"])
        old = prior["pages"][0]["diagnosis"]
        old["copy_hint"]["estimated_combined_chars"] = 12345
        old["controls"][0]["metrics"]["rendered_svg_chars"] = 12345
        warm = self.rejected(doc, prior=prior)
        self.assertEqual(warm["diagnostic_preflights"], 2)
        self.assertEqual(warm["pages"][0]["diagnosis"], original)
        short = self.rejected(_document(_two_flows(6)), prior=prior)
        self.assertNotIn("copy_hint", short["pages"][0]["diagnosis"])

    def test_no_advice_on_stronger_findings_unverified_input_or_verbatim(self):
        cases = (
            (_document(_tight()), "observed_pair_copy_over_limit"),
            (_document(_units()), "symbol_count_domain"),
            (_document(dict(_two_flows(), verbatim_artifact=True)), "no_joint_fit_found"),
            (dict(_document(_two_flows()), sources=[{"id": "ledger", "revision": 1}]), "evidence"),
        )
        for doc, expected in cases:
            with self.subTest(expected=expected):
                note = self.rejected(doc)["pages"][0]["diagnosis"]
                self.assertEqual(note["first_step"]["code"], expected)
                self.assertNotIn("copy_hint", note)

    def test_same_length_header_source_or_unknown_owner_suppress_hint_only(self):
        # Scope identity and counts are unchanged even when a carrier silently drifts.
        baseline = self.rejected(_document(_two_flows()))["pages"][0]["diagnosis"]
        observe = diagnosis._observe

        def altered(item, blocks, snapshots, **kwargs):
            if snapshots:
                if key in ("抽检范围", "抽检记录"):
                    self.assertIn(key, kwargs["svg"])
                    kwargs["svg"] = kwargs["svg"].replace(key, "书面核验")
                else:
                    nodes = kwargs["layout_report"]["nodes"]
                    carrier = next(t for t in nodes if t["id"] == "a-header--title")
                    carrier["parent_id"] = key
            return observe(item, blocks, snapshots, **kwargs)

        for key in ("抽检范围", "抽检记录", "unknown", "a-header--title"):
            with self.subTest(key=key), patch.object(diagnosis, "_observe", side_effect=altered):
                note = self.rejected(_document(_two_flows()))["pages"][0]["diagnosis"]
                self.assertEqual(note["first_step"], baseline["first_step"])
                self.assertEqual(note["outcome"], "both_fit")
                self.assertNotIn("copy_hint", note)

    def test_control_scope_without_search_observation_is_not_comparable(self):
        original = solver.preflight_document

        def early(draft, **kwargs):
            if _is_probe(draft["pages"][0]):
                return original(draft, **kwargs)
            raise ValueError("container cannot contain its children")

        with patch.object(solver, "preflight_document", side_effect=early):
            note = self.rejected(_document(_two_flows()))["pages"][0]["diagnosis"]
        self.assertEqual(note["scope_check"], "matched_controls_only")
        self.assertEqual(note["outcome"], "both_fit")
        self.assertNotIn("copy_hint", note)

    def test_cli_exposes_advice_in_failure_report_only(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            data = _document(_two_flows())
            (root / "intent.json").write_text(json.dumps(data), encoding="utf8")
            cli = Path(solver.__file__).with_name("report_engine.py")
            proc = subprocess.run(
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
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("no eligible", json.loads(proc.stderr)["error"])
            self.assertFalse((root / "author.json").exists())
            self.assertEqual(json.loads((root / "intent.json").read_text("utf8")), data)
            report = json.loads((root / "report.json").read_text("utf8"))
            hint = report["pages"][0]["diagnosis"]["copy_hint"]
            self.assertEqual(hint["estimated_combined_chars"], 217)
            self.assertIn("保留事实", hint["review"])


if __name__ == "__main__":
    unittest.main()
