"""End-to-end group and chart constraints, semantic vetoes and real artifact binding."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SKILL = PROJECT / "skill-src/how-to-report"
sys.path[:0] = [str(SKILL / "scripts"), str(PROJECT / "skill-src/shared/scripts")]
from presentation_pagination import PaginationError, paginate_document
from presentation_compiler import build_project
from report_ppt import fingerprint


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def request():
    return load(SKILL / "assets/design-system/examples/pagination-resize.json")


def review(basis="claim", decision="reject"):
    return {"group_ids": ["evidence", "condition"], "basis": basis, "decision": decision,
            "reason": "资格决定与例外审批分别表决。"}


class BuildPaginationTests(unittest.TestCase):
    def test_select_resize_and_bind_real_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out, pptx = root / "built", root / "built.pptx"
            source = SKILL / "assets/design-system/examples/pagination-resize.json"
            process = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SKILL / "scripts/report_engine.py"), "build",
                "--input", str(source), "--output", str(out), "--geometry-policy", "computed", "--pptx", str(pptx)],
                stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8")
            self.assertEqual(process.returncode, 0, process.stderr)
            receipt = load(out / "engine-receipt.json")["pagination_review"]
            evidence = out / receipt["ref"]
            self.assertEqual(receipt["sha256"], hashlib.sha256(evidence.read_bytes()).hexdigest())
            result = load(evidence)
            self.assertEqual((result["before_page_count"], result["actual_page_count"]), (2, 1))
            search = result["search"]
            self.assertTrue(result["search_performed"])
            self.assertEqual(search["selected_path"][0]["size_policy"], "compact")
            original, compact = search["intervals"][0]["candidates"]
            frames = []
            for candidate in (original, compact):
                solved = candidate["grid_report"]["pages"][0]["candidates"][0]["layout_report"]["nodes"]
                frames.append(next(n["frame"][2:] for n in solved if n["id"] == "quantities"))
            self.assertEqual(frames, [[1184, 473.6], [470, 188]])
            before, after = search["intervals"][-1]["candidates"]
            self.assertEqual((before["status"], after["status"]), ("fail", "pass"))
            self.assertEqual(before["grid_report"]["pages"][0]["candidates"][0]["diagnostic"]["axis"], "y")
            source = request()
            for i, group in enumerate(search["selected_grid_request"]["pages"][0]["groups"]):
                self.assertEqual(group["blocks"][0]["element"], source["groups"][i]["blocks"][0]["element"])
            author = load(out / "inputs/presentation.project.json")
            self.assertEqual(author["facts"], source["facts"])
            self.assertEqual(result["pages"][0]["svg_sha256"], load(out / "engine-receipt.json")["pages"][0]["svg_sha256"])
            binding = load(Path(str(pptx) + ".final-binding.json"))
            self.assertEqual(binding["artifact_sha256"], hashlib.sha256(pptx.read_bytes()).hexdigest())
            self.assertEqual(binding["checked_inputs"]["sources"][evidence.name], receipt["sha256"])
            replay = build_project(author, root / "replayed", geometry_policy="computed")
            self.assertEqual(replay["pagination_review"]["input_mode"], "saved_selection_replayed_at_build")
            author["pages"][0]["job"] = "A different presentation decision"
            with self.assertRaisesRegex(ValueError, "replayed pagination selection differs"):
                build_project(author, root / "stale", geometry_policy="computed")
            self.assertFalse((root / "stale").exists())

    def test_saved_merge_cannot_survive_changed_or_unreplayable_permission(self):
        author, _ = paginate_document(request())
        self.assertEqual(len(author["pages"]), 1)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for decision in ("reject", "pending"):
                updated = deepcopy(author)
                revised = updated["pagination_source"]["request"]
                revised["constraints"]["merge_reviews"] = [review(decision=decision)]
                for with_hash in (False, True):
                    if with_hash:
                        updated["brief"]["pagination_usage"]["request_sha256"] = fingerprint(revised)
                    out = root / (decision + str(with_hash))
                    with self.subTest(decision=decision, with_hash=with_hash), self.assertRaisesRegex(ValueError, "pagination"):
                        build_project(updated, out, geometry_policy="computed")
                    self.assertFalse(out.exists())
            damaged = deepcopy(author)
            del damaged["pagination_source"]
            with self.assertRaisesRegex(ValueError, "source is missing"):
                build_project(damaged, root / "missing", geometry_policy="computed")
            failed = deepcopy(author)
            revised = failed["pagination_source"]["request"]
            revised["budget"] = {"max_interval_pattern_evaluations": 0}
            failed["brief"]["pagination_usage"]["request_sha256"] = fingerprint(revised)
            with self.assertRaises(PaginationError):
                build_project(failed, root / "failed", geometry_policy="computed")
            self.assertFalse((root / "failed").exists())

    def test_physical_feasibility_is_not_review_approval(self):
        for basis, decision in [("topic", "reject"), ("claim", "reject"), ("narrative", "pending")]:
            with self.subTest(basis=basis):
                source = request()
                source["constraints"]["merge_reviews"] = [review(basis, decision)]
                author, report = paginate_document(source)
                self.assertEqual(len(author["pages"]), 2)
                union = report["intervals"][-1]
                self.assertEqual(union["status"], "semantic_" + ("rejected" if decision == "reject" else "pending"))
                self.assertEqual(union["physical_status"], "pass")
                self.assertEqual(union["merge_reviews"], [review(basis, decision)])
                self.assertFalse(report["adjacent_merge_evidence"][0]["cannot_merge_proven"])
                self.assertEqual(report["optimal_within_declared_constraints"], decision != "pending")
                self.assertEqual(report["independent_review"], "not_verified")

    def test_nonadjacent_opinion_is_recorded_and_pair_approval_does_not_approve_a_third_group(self):
        source = request()
        extra = deepcopy(source["groups"][-1])
        extra["id"] = "resolution"
        extra["blocks"][0].update(id="resolution-text", element={"type": "text", "text": "批准在原口径下执行。"})
        source["groups"].append(extra)
        source["constraints"]["merge_regions"][0].append("resolution")
        source["baseline_pages"].append(["resolution"])
        yes = review(decision="accept")
        remote = {**yes, "group_ids": ["evidence", "resolution"], "basis": "narrative"}
        source["constraints"].update(merge_reviews=[yes], nonadjacent_reviews=[remote])
        _, measured = paginate_document(source)
        self.assertEqual(measured["nonadjacent_reviews"], [remote])
        actual = {tuple(i["group_ids"]): i for i in measured["intervals"]}
        self.assertEqual(actual["evidence", "condition"]["review_state"], "accepted_as_declared")
        self.assertEqual(actual["evidence", "condition", "resolution"]["review_state"], "no_review_record")
        self.assertNotIn(("evidence", "resolution"), actual)

    def test_fixed_deck_and_historical_declared_selection_stay_reviewable(self):
        source = request()
        source["constraints"]["break_before"] = ["condition"]
        source["constraints"]["merge_reviews"] = [review()]
        author, report = paginate_document(source)
        del author["pagination_source"]
        del author["brief"]["pagination_usage"]["replay_required"]  # v0.18 pagination authors had no source
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for kind in ("historical_selection_without_replay", "fixed_pages"):
                out = path / kind
                result = build_project(author, out, geometry_policy="computed")["pagination_review"]
                self.assertEqual((result["input_mode"], result["search_performed"]), (kind, False))
                fixed = load(out / result["ref"])
                self.assertEqual(len(fixed["adjacent_pairs"]), 1)
                self.assertEqual(fixed["adjacent_pairs"][0]["status"], "awaiting_group_and_semantic_boundaries")
                self.assertEqual(len(fixed["pages"]), 2)
                self.assertEqual(fixed["independent_review"], "not_verified")
                author["brief"].pop("pagination_usage", None)

    def test_keep_with_veto_and_invalid_nonadjacent_votes_do_not_select(self):
        source = request()
        source["constraints"].update(merge_reviews=[review()], keep_together=[["evidence", "condition"]])
        with self.assertRaises(PaginationError) as raised:
            paginate_document(source)
        self.assertEqual(raised.exception.report["intervals"][-1]["physical_status"], "pass")
        source["constraints"]["nonadjacent_reviews"] = [review()]
        with self.assertRaisesRegex(PaginationError, "correct adjacency"):
            paginate_document(source)


if __name__ == "__main__":
    unittest.main()
