"""Real measured interval edges, protected semantics and bounded DP results."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "skill-src/how-to-report"
sys.path[:0] = [str(SOURCE / "scripts"), str(ROOT / "skill-src/shared/scripts")]
from presentation_pagination import PaginationError, paginate_document


def request(lines=9):
    groups = [{"id": f"group-{i}", "role": "flow", "blocks": [{"id": f"text-{i}",
        "element": {"type": "text", "role": "body", "text": "\n".join(f"合成组{i}记录{j}：保留输入与条件。" for j in range(lines))}}]} for i in range(3)]
    return {"pagination_request_version": "0.1", "project_id": "pagination-test", "title": "合成分页验证", "groups": groups,
        "patterns": ["grid.G01"], "constraints": {"merge_regions": [[g["id"] for g in groups]]},
        "facts": {"scope": {"value": "synthetic"}}, "sources": [{"id": "synthetic-source", "kind": "synthetic"}]}


def walk(node):
    yield node
    for child in node.get("children", []):
        yield from walk(child)


class PaginationTests(unittest.TestCase):
    def test_three_existing_groups_fit_two_pages_and_adjacent_union_fails_measurement(self):
        source = request()
        from presentation_grid_planner import plan_grid_document
        baseline, _ = plan_grid_document({"grid_request_version": "0.1", "project_id": "three-page-baseline", "pages": [
            {"id": f"baseline-{i}", "title": source["title"], "patterns": source["patterns"], "groups": [group]}
            for i, group in enumerate(source["groups"])]})
        self.assertEqual(len(baseline["pages"]), 3)
        author, report = paginate_document(source)
        self.assertEqual(report["page_count"], 2)
        self.assertTrue(report["optimal_within_declared_constraints"])
        self.assertEqual(report["budget"]["interval_pattern_evaluations"], 6)
        self.assertEqual(report["budget"]["layout_candidates"], 6)
        self.assertEqual(len(author["pages"]), 2)
        evidence = report["adjacent_merge_evidence"][0]
        self.assertTrue(evidence["cannot_merge_proven"])
        merged = next(i for i in report["intervals"] if i["id"] == evidence["combined_interval"])
        failures = merged["candidates"][0]["grid_report"]["pages"][0]["candidates"]
        self.assertTrue(any(c.get("required_height", 0) > 720 for c in failures))

    def test_semantic_region_boundaries_prevent_unauthorized_merge(self):
        source = request(lines=1)
        source["constraints"]["merge_regions"] = [[group["id"]] for group in source["groups"]]
        _, report = paginate_document(source)
        self.assertEqual(report["page_count"], 3)
        self.assertTrue(all(item["cannot_merge_proven"] for item in report["adjacent_merge_evidence"]))
        self.assertTrue(all(item["diagnostics"][0]["code"] == "semantic_region_boundary" for item in report["adjacent_merge_evidence"]))

    def test_keep_together_cannot_be_split_to_hide_capacity_failure(self):
        source = request()
        source["constraints"]["keep_together"] = [[group["id"] for group in source["groups"]]]
        with self.assertRaises(PaginationError) as raised:
            paginate_document(source)
        self.assertEqual(raised.exception.report["status"], "infeasible")
        self.assertTrue(raised.exception.report["infeasibility_proven_within_declared_constraints"])
        self.assertEqual(raised.exception.report["budget"]["layout_candidates"], 1)
        source["constraints"]["break_before"] = ["group-1"]
        with self.assertRaisesRegex(PaginationError, "conflicts"):
            paginate_document(source)

    def test_budget_limited_complete_path_is_feasible_but_not_optimal(self):
        source = request()
        source["budget"] = {"max_interval_pattern_evaluations": 3, "max_layout_candidates": 3}
        author, report = paginate_document(source)
        self.assertEqual(len(author["pages"]), 3)
        self.assertEqual(report["status"], "budget_exhausted_feasible")
        self.assertFalse(report["optimal_within_declared_constraints"])
        self.assertTrue(all(not item["cannot_merge_proven"] for item in report["adjacent_merge_evidence"]))
        self.assertGreater(report["budget"]["skipped_interval_patterns"], 0)
        source["budget"]["max_layout_candidates"] = 0
        with self.assertRaises(PaginationError) as raised:
            paginate_document(source)
        self.assertEqual(raised.exception.report["status"], "budget_exhausted_no_complete_path")
        self.assertFalse(raised.exception.report["infeasibility_proven_within_declared_constraints"])

    def test_author_content_facts_order_and_result_are_deterministic(self):
        source = request()
        untouched = deepcopy(source)
        first, first_report = paginate_document(source)
        second, second_report = paginate_document(source)
        self.assertEqual(source, untouched)
        self.assertEqual(first, second)
        self.assertEqual(first_report, second_report)
        self.assertEqual(first["facts"], source["facts"])
        self.assertEqual(first["sources"], source["sources"])
        actual = [(node["id"], node["element"]["text"]) for page in first["pages"] for node in walk(page["layout"])
                  if node.get("element", {}).get("type") == "text" and node["id"].startswith("text-")]
        expected = [(g["blocks"][0]["id"], g["blocks"][0]["element"]["text"]) for g in source["groups"]]
        self.assertEqual(actual, expected)

    def test_registered_chart_and_two_design_blocks_are_measured_in_one_page(self):
        grid = json.loads((SOURCE / "assets/design-system/examples/template-design-composition.json").read_text(encoding="utf-8"))
        page = grid["pages"][0]
        source = {"pagination_request_version": "0.1", "project_id": "pagination-design-chart", "title": page["title"],
            "groups": page["groups"], "patterns": page["patterns"], "bands": page["bands"], "brief": grid["brief"],
            "constraints": {"merge_regions": [[g["id"] for g in page["groups"]]]}}
        author, report = paginate_document(source)
        self.assertEqual(report["page_count"], 1)
        self.assertTrue(report["optimal_within_declared_constraints"])
        nodes = list(walk(author["pages"][0]["layout"]))
        self.assertEqual(sum("template_design_source" in n.get("metadata", {}) for n in nodes), 2)
        self.assertTrue(any(n.get("element", {}).get("asset") == "chart.lollipop" for n in nodes))

    def test_oversized_single_group_has_real_failure_and_no_partial_author(self):
        source = request(lines=80)
        source["groups"] = source["groups"][:1]
        source["constraints"]["merge_regions"] = [["group-0"]]
        with self.assertRaises(PaginationError) as raised:
            paginate_document(source)
        report = raised.exception.report
        self.assertEqual(report["status"], "infeasible")
        candidate = report["intervals"][0]["candidates"][0]["grid_report"]["pages"][0]["candidates"][0]
        self.assertEqual(candidate["diagnostic"]["code"], "layout_overflow")
        self.assertGreater(candidate["required_height"], 720)


if __name__ == "__main__":
    unittest.main()
