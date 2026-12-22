"""Contract and end-to-end checks for supplied pairs in a storyline."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1] / "skill-src"
SCRIPTS = SRC / "how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(SRC / "shared/scripts")]

from presentation_auto_layout import AutoLayoutError, solve_auto_layout
from presentation_chart_assets import describe_chart_asset
from presentation_copy_budget import copy_budget
from presentation_library import profile_identity
from presentation_storyline_bridge import (
    compile_storyline_to_author,
    plan_storyline,
    storyline_template,
)
from presentation_ui_blocks import UI_BLOCKS
from report_ppt import DEFAULT_TEMPLATE, fingerprint


def story():
    table = {
        "id": "groups",
        "block": "evidence_table",
        "focus_role": "context",
        "heading": "分组记录",
        "table_style": "full_grid_white",
        "columns": ["组别", "已登记", "已复核"],
        "rows": [["甲", "20", "16"], ["乙", "10", "7"]],
    }
    flow = {
        "id": "audit-process",
        "block": "process_flow",
        "focus_role": "focal",
        "nodes": [
            {"id": "register", "label": "登记"},
            {"id": "review", "label": "复核"},
            {"id": "file", "label": "归档"},
        ],
        "edges": [{"from": "register", "to": "review"}, {"from": "review", "to": "file"}],
    }
    page = {
        "id": "check",
        "role": "evidence",
        "title": "登记与复核",
        "claim": "已登记30项，复核完成23项",
        "claim_highlight": "复核完成23项",
        "source": "合成台账",
        "blocks": [{"id": "pair", "block": "auto_layout", "items": [table, flow]}],
    }
    return {
        "storyline_version": "0.1",
        "project_id": "demo",
        "audience": "工作组",
        "decision_goal": "核定待复核记录",
        "pages": [page],
    }


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def visual_example(kind):
    value = UI_BLOCKS[kind]["example"]
    if not isinstance(value, dict):
        raise TypeError(f"expected a visual block for {kind}")
    return deepcopy(value)


class StorylinePairTests(unittest.TestCase):
    def test_route_keeps_no_payload_and_counts_the_focal_side(self):
        request = story()
        other = deepcopy(request["pages"][0])
        other.update(id="other", title="后续复核")
        other["blocks"][0]["id"] = "p2"
        items = other["blocks"][0]["items"]
        items.reverse()
        for item in items:
            item["id"] += "B"
        request["pages"].append(other)
        snapshot = deepcopy(request)
        with (
            patch("presentation_auto_layout.solve_auto_layout", side_effect=AssertionError),
            patch("presentation_storyline_bridge._skeleton_for_token", side_effect=AssertionError),
        ):
            plan = plan_storyline(request)
        self.assertTrue(plan["valid"])
        self.assertEqual(request, snapshot)
        self.assertEqual(plan["pages"], plan["_compiled_plans"])
        self.assertEqual(plan["pages"][0]["focus_roles"], ["context", "focal"])
        self.assertEqual(plan["deck_visual_summary"]["consecutive_repeats"], ["other (process_flow)"])
        encoded = json.dumps(plan, ensure_ascii=False)
        for token in ("分组记录", "合成台账", "复核完成23项", "audit-process", "table_style", "ratios", "rows"):
            self.assertNotIn(token, encoded)

    def test_supplied_items_survive_without_skeleton_skins_or_hardcoded_tags(self):
        request = story()
        request["deck_skin_lock"] = {"table_style": "three_line"}
        request["pages"][0]["notes"] = "本期复核范围为已登记的30项记录。"
        request["pages"][0]["blocks"][0]["items"][1].update(block="ui.process_flow", focus_tag="核查步骤")
        snapshot = deepcopy(request)
        author, report = compile_storyline_to_author(request)
        self.assertEqual(request, snapshot)
        page = author["pages"][0]
        header, group, footer = page["blocks"]
        self.assertEqual(header["takeaway_highlight"], request["pages"][0]["claim_highlight"])
        self.assertEqual(footer["text"], "来源：合成台账")
        self.assertEqual(page["notes"], request["pages"][0]["notes"])
        self.assertIn(group["block"], ("stack", "split"))
        self.assertEqual(group["items"], snapshot["pages"][0]["blocks"][0]["items"])
        self.assertEqual(group["id"], "pair")
        self.assertEqual(report["auto_layout"]["author_sha256"], fingerprint(author))
        self.assertEqual(report["supplied_pages"], ["check"])
        self.assertEqual(report["example_pages"], [])
        self.assertEqual(report["auto_layout"]["semantic_quality"], "not_assessed")
        intent = deepcopy(author)
        intent["pages"][0]["blocks"][1] = snapshot["pages"][0]["blocks"][0]
        direct, evidence = solve_auto_layout(intent)
        self.assertEqual(direct, author)
        self.assertEqual(evidence["pages"][0]["metrics"], report["auto_layout"]["pages"][0]["metrics"])

    def test_content_pages_coexist_with_original_skeletons_and_backup_divider(self):
        sketch = storyline_template()
        sketch["backup_divider"] = True
        before, _ = compile_storyline_to_author(sketch)
        page = story()["pages"][0]
        page.update(section="backup", kicker="范围")
        sketch["pages"].insert(0, page)
        author, report = compile_storyline_to_author(sketch)
        self.assertEqual(author["pages"][:-2], before["pages"])
        self.assertEqual(author["pages"][-2]["id"], "backup-divider")
        self.assertEqual(author["pages"][-1]["blocks"][0]["kicker"], "BACKUP · 范围")
        self.assertEqual(report["supplied_pages"], ["check"])
        self.assertEqual(report["example_pages"], [p["id"] for p in before["pages"][1:]])
        self.assertEqual(before["pages"][2]["blocks"][1]["block"], "split")

    def test_provenance_and_strict_facts_remain_live_across_the_entire_deck(self):
        request = story()
        request.update(
            revision=3,
            facts={"count": {"value": 23}, "deferred": {"value": 7}},
            brief={
                "fact_binding_policy": "strict",
                "execution_ledger_verified": True,
                "confidentiality_level": "C1",
                "design_profile": profile_identity(),
            },
            fact_registry={"facts": []},
            fact_disposition={},
        )
        page = request["pages"][0]
        page["claim"] = "已登记30项，复核完成{{fact:count}}项"
        with self.assertRaisesRegex(AutoLayoutError, "unbound"):
            compile_storyline_to_author(request)
        other = deepcopy(page)
        other.update(id="checkB", title="待复核记录", claim="待复核{{fact:deferred}}项", claim_highlight="7项")
        other["blocks"][0]["id"] = "pairB"
        for item in other["blocks"][0]["items"]:
            item["id"] += "B"
        request["pages"].append(other)
        author, report = compile_storyline_to_author(request)
        self.assertEqual(len(report["auto_layout"]["pages"]), 2)
        for key in ("facts", "revision", "fact_registry", "fact_disposition"):
            self.assertEqual(author[key], request[key])
        for key, value in request["brief"].items():
            self.assertEqual(author["brief"][key], value)
        self.assertEqual(author["pages"][0]["blocks"][0]["takeaway"], page["claim"])
        self.assertEqual(author["pages"][1]["blocks"][0]["takeaway_highlight"], "7项")
        request["facts"]["count"]["value"] = 22
        with self.assertRaisesRegex(AutoLayoutError, "contiguous substring") as caught:
            compile_storyline_to_author(request, prior=report)
        self.assertEqual(caught.exception.report["code"], "unmatched_takeaway_highlight")
        page["claim_highlight"] = "22项"
        _, refreshed = compile_storyline_to_author(request, prior=report)
        self.assertNotEqual(report["auto_layout"]["author_sha256"], refreshed["auto_layout"]["author_sha256"])
        self.assertEqual(refreshed["auto_layout"]["cache_hits"], 0)
        self.assertEqual(refreshed["auto_layout"]["deprioritized"], 0)

    def test_unverified_completion_does_not_turn_into_a_completed_status(self):
        request = story()
        request["execution_ledger_verified"] = False
        item = visual_example("status_track")
        item.update(focus_role="context")
        request["pages"][0]["blocks"][0]["items"][0] = item
        with self.assertRaises(AutoLayoutError) as caught:
            compile_storyline_to_author(request)
        self.assertEqual(caught.exception.report["layer"], "evidence")
        self.assertEqual(caught.exception.report["measured"], 0)

    def test_misplaced_groups_and_cross_page_id_collisions_never_enter_search(self):
        for key in ("layout", "visual", "composition", "auto_layout", "visual_hint"):
            request = story()
            pg = request["pages"][0]
            pg[key] = pg.pop("blocks")[0]
            with self.subTest(key=key), self.assertRaisesRegex(AutoLayoutError, "one auto_layout"):
                compile_storyline_to_author(request)
        for identity in ("check-hdr", "check-foot", "invalid id", "other", "other-hdr"):
            request = story()
            request["pages"][0]["blocks"][0]["id"] = identity
            request["pages"].append({"id": "other", "title": "备查清单", "visual_hint": "evidence_table"})
            with self.subTest(identity=identity), self.assertRaisesRegex(AutoLayoutError, "block id"):
                compile_storyline_to_author(request)

    def test_known_source_versions_and_unverified_citations_are_distinct(self):
        request = story()
        request["sources"] = [{"id": "ledger", "revision": 3}]
        request["facts"] = {"reviewed": {"value": 23}}
        request["brief"] = {"fact_binding_policy": "strict"}
        page = request["pages"][0]
        page["source_ref"] = {"id": "ledger", "revision": 3}
        table = page["blocks"][0]["items"][0]
        table["source_ref"] = "《工作底稿》第四节"
        table["fact_ref"] = " reviewed "
        authored, report = compile_storyline_to_author(request)
        self.assertEqual(authored["pages"][0]["source_ref"], page["source_ref"])
        self.assertEqual(authored["pages"][0]["blocks"][1]["items"][0], table)
        self.assertEqual(report["unverified_source_ref_pages"], ["check"])
        for changes in (
            {"fact_ref": "missing"},
            {"source_ref": {"id": "ledger", "revision": 2}},
            {"source_ref": {"id": "missing", "revision": 3}},
            {"source_ref": {"id": "ledger", "revision": True}},
        ):
            with self.subTest(changes=changes), self.assertRaises(AutoLayoutError) as error:
                bad = deepcopy(request)
                bad["pages"][0]["blocks"][0]["items"][0].update(changes)
                compile_storyline_to_author(bad)
            self.assertEqual(error.exception.report["measured"], 0)
            self.assertEqual(error.exception.report["layer"], "evidence")

    def test_explicit_bad_requests_cannot_become_illustrative_skeletons(self):
        for changes in (
            {"blocks": None},
            {"blocks": []},
            {"blocks": [{"block": "split"}]},
            {"auto_layout": {}},
            {"visual_hint": "process_flow"},
            {"secondary_hint": "evidence_table"},
            {"secondary_logic": "对照"},
            {"left_focus_tag": "冲突"},
            {"role": "cover"},
            {"role": "ending"},
            {"source": ""},
            {"source": "来源：请替换为真实出处"},
            {"claim": {}},
            {"claim_highlight": True},
            {"frame": [1, 2, 3, 4]},
            {"layout_version": "8"},
            {"page_role": "divider"},
        ):
            with self.subTest(changes=changes):
                request = story()
                request["pages"][0].update(changes)
                self.assertFalse(plan_storyline(request)["valid"])
                with self.assertRaises(AutoLayoutError):
                    compile_storyline_to_author(request)
        for changes in (
            {"storyline_version": "9"},
            {"schema_version": "2"},
            {"brief": []},
            {"fact_binding_policy": "strcit"},
            {"execution_ledger_verified": "false"},
            {"theme_pack": "A", "brief": {"theme_pack": "B"}},
        ):
            with self.subTest(changes=changes), self.assertRaises(AutoLayoutError):
                compile_storyline_to_author({**story(), **changes})

    def test_rejects_nested_geometry_and_ambiguous_ids_without_rejecting_business_data(self):
        changes = [
            lambda group: group.update(ratios=[2, 1]),
            lambda group: group["items"].append({"block": "kpi_strip"}),
            lambda group: group["items"][1].update(id="groups"),
            lambda group: group["items"][1].update(focus_role="context"),
            lambda group: group["items"][0].update(options={"margin": 5}),
            lambda group: group["items"][0].update(style={"bounds": [1, 2]}),
            lambda group: group["items"][1]["nodes"][0].update(x=1),
            lambda group: group["items"][1]["nodes"][0].update(col=1),
        ]
        for i, change in enumerate(changes):
            request = story()
            change(request["pages"][0]["blocks"][0])
            with self.subTest(i=i), self.assertRaises(AutoLayoutError) as error:
                compile_storyline_to_author(request)
            self.assertEqual(error.exception.report["measured"], 0)
        for kind in ("quadrant_matrix", "tree_diagram", "bridge_gap", "chart.voronoi", "chart.contour-map"):
            request = story()
            if kind.startswith("chart."):
                item = dict(describe_chart_asset(kind)["example"], block="ft_chart", id="plot")
            else:
                item = visual_example(kind)
            item["focus_role"] = "context"
            request["pages"][0]["blocks"][0]["items"][0] = item
            with self.subTest(kind=kind):
                self.assertTrue(plan_storyline(request)["valid"])

    def test_the_documented_example_is_measurable_and_meets_the_copy_budget(self):
        content = (SCRIPTS.parent / "references/storyline-to-ppt-bridge.md").read_text(encoding="utf-8")
        self.assertIn("(report-standard.md)", content)
        request = json.loads(content.split("```json", 1)[1].split("```", 1)[0])
        author, report = compile_storyline_to_author(request)
        self.assertTrue(report["auto_layout"]["valid"])
        budget = copy_budget(author)
        self.assertFalse(budget["voice_flagged_pages"])
        self.assertFalse(budget["exceeds_user_200_pages"])


class StorylinePairCliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "src"
        self.source.mkdir()
        self.path = self.source / "story.json"

    def save(self, value):
        self.path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def cli(self, *args, valid=True):
        cp = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPTS / "report_engine.py"), *args],
            cwd=self.root,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(cp.returncode, 0 if valid else 1, cp.stderr or cp.stdout)
        return json.loads(cp.stdout if valid else cp.stderr)

    def test_cli_rebases_sources_and_replays_the_exact_measure_command(self):
        request = story()
        ledger = self.source / "ledger.txt"
        ledger.write_bytes(b"20 16\n10 7\n")
        request["sources"] = [
            {
                "id": "source1",
                "revision": 1,
                "binding": {
                    "kind": "local",
                    "ref": ledger.name,
                    "sha256": hashlib.sha256(ledger.read_bytes()).hexdigest(),
                },
            }
        ]
        self.save(request)
        planned = self.cli("route", "--storyline", self.path)
        self.assertNotIn("_compiled_plans", planned)
        self.assertNotIn("分组记录", json.dumps(planned, ensure_ascii=False))
        self.assertEqual(list(self.root.iterdir()), [self.source])
        result = self.cli("draft", "--storyline", self.path, "--output", "dest/author.json")
        report = self.root / "dest/author.layout.json"
        self.assertEqual(result["report_output"], str(report.resolve()))
        self.assertEqual(result["asset_root"], str(self.source.resolve()))
        self.assertEqual(result["supplied_pages"], ["check"])
        self.assertEqual(result["example_pages"], [])
        self.assertEqual(read(self.path), request)
        authored = read(result["output"])
        self.assertEqual(Path(authored["sources"][0]["binding"]["ref"]), ledger.resolve())
        measured = subprocess.run(
            result["measure_command"], cwd=self.root, capture_output=True, encoding="utf-8", check=False
        )
        self.assertEqual(measured.returncode, 0, measured.stderr)
        self.assertEqual(json.loads(measured.stdout)["input_sha256"], read(report)["auto_layout"]["author_sha256"])
        retry = self.cli(
            "draft",
            "--storyline",
            self.path,
            "--output",
            "dest/new.json",
            "--prior-report",
            report,
            "--assets",
            self.root,
            "--tokens",
            DEFAULT_TEMPLATE / "templates/tokens.json",
            "--report",
            "dest/explicit.json",
        )
        self.assertEqual(retry["asset_root"], str(self.root.resolve()))
        self.assertIn("--tokens", retry["measure_command"])
        ledger.write_bytes(b"changed")
        failed = self.cli("draft", "--storyline", self.path, "--output", "dest/stale.json", valid=False)
        self.assertFalse(read(failed["diagnostic"]["report"])["valid"])
        self.assertFalse((self.root / "dest/stale.json").exists())

    def test_rejections_and_collisions_do_not_leave_an_invalid_author(self):
        request = story()
        request["theme_pack"] = "A"
        self.save(request)
        base = ("draft", "--storyline", self.path, "--output", "out.json")
        for options, word in (
            (("--init",), "another"),
            (("--report", "out.json"), "distinct"),
            (("--report", "out.json/nested.json"), "distinct"),
            (("--report", SCRIPTS / "report.json"), "outside"),
            (("--report", self.path), "exists"),
        ):
            with self.subTest(options=options):
                self.assertIn(word, self.cli(*base, *options, valid=False)["error"])
        self.assertFalse((self.root / "out.layout.json").exists())
        failed = self.cli(*base, "--theme-pack", "B", valid=False)
        self.assertIn("conflicts", failed["error"])
        report = Path(failed["diagnostic"]["report"])
        old = report.read_bytes()
        self.assertIn("exists", self.cli(*base, valid=False)["error"])
        self.assertEqual(report.read_bytes(), old)
        self.assertEqual(read(self.path), request)
        self.assertFalse((self.root / "out.json").exists())
        self.save(storyline_template())
        legacy = self.cli("draft", "--storyline", self.path, "--output", "legacy.json")
        self.assertNotIn("report_output", legacy)
        self.assertFalse((self.root / "legacy.layout.json").exists())
