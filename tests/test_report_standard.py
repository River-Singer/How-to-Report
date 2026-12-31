"""Lock the report writing standard so it cannot be silently forgotten or reverted.

Covers: the single-source standard text, its wiring into every entry point and generated
package, the absence of the superseded oral-presenter stance, the copy/voice lint, the four
argument-diagram blocks, the audit checklist hand-off and the cleanliness of shipped examples.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SRC = PROJECT / "skill-src"
SHARED = SRC / "shared"
OWN = SRC / "how-to-report"
ENGINE = OWN / "scripts" / "report_engine.py"
sys.path.insert(0, str(SHARED / "scripts"))
sys.path.insert(0, str(OWN / "scripts"))

from presentation_copy_budget import copy_budget, voice_flags  # noqa: E402
from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS, lower_ui_block  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402

SPEC = importlib.util.spec_from_file_location("standard_packager", PROJECT / "tools" / "package_skills.py")
packager = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packager)

STANDARD = "references/report-standard.md"
SUPERSEDED = ("口语入文", "向本场听众开口", "讲给本场听众", "当面提请定事", "亮出主语", "张嘴就能接", "开口念三句")


def links_of(path: Path, skill: str, relative: str) -> set:
    text = path.read_text(encoding="utf-8-sig")
    return {packager.local_target(skill, relative, link) for link in packager.markdown_links(text)} - {None}


class ReportStandardTests(unittest.TestCase):
    def test_standard_has_ten_rules_scope_and_enforcement(self):
        text = (SHARED / STANDARD).read_text(encoding="utf-8")
        for n in range(1, 11):
            self.assertRegex(text, rf"(?m)^{n}\. \*\*")
        for phrase in ("书面议论体", "论点", "论据", "论证", "下一步安排", "隐性第一人称", "请您", "200 字",
                       "260 字", "ui.status_track", "ui.fork_paths", "ui.interval_timeline", "ui.composition_bar",
                       "copy_budget", "voice_flags", "汇报辅导", "黑灰白", "≥9pt"):
            self.assertIn(phrase, text)

    def test_every_entry_point_links_the_standard(self):
        cases = [
            (OWN / "SKILL.md", "how-to-report", "SKILL.md", STANDARD),
            (OWN / "references" / "topic-index.md", "how-to-report", "references/topic-index.md", STANDARD),
            (OWN / "references" / "ppt-storybook.md", "how-to-report", "references/ppt-storybook.md", STANDARD),
            (SRC / "report-audit" / "SKILL.md", "report-audit", "SKILL.md", STANDARD),
            (SHARED / "references" / "audience-copy.md", "how-to-report", "references/audience-copy.md", STANDARD),
            (SHARED / "references" / "ppt-data-display.md", "how-to-report", "references/ppt-data-display.md", STANDARD),
            (PROJECT / "tools" / "package-entries" / "business-discovery.md", "business-discovery", "SKILL.md", STANDARD),
        ]
        for path, skill, relative, target in cases:
            with self.subTest(path=path.name):
                self.assertIn(target, links_of(path, skill, relative))
        suite = links_of(PROJECT / "SKILL.md", "how-to-report-suite", "SKILL.md")
        self.assertIn("skills/how-to-report/references/report-standard.md", suite)

    def test_generated_packages_ship_the_standard(self):
        packages = packager.expected_packages(PROJECT)
        for skill in ("how-to-report", "report-audit"):
            self.assertIn(STANDARD, packages[skill], skill)
            self.assertEqual(packages[skill][STANDARD], (SHARED / STANDARD).read_bytes())
        bd = packager.expected_bd(PROJECT)
        self.assertIn(STANDARD, bd)
        # The standard stays self-contained so the minimal BD projection does not pull HTR-only knowledge.
        self.assertEqual(links_of(SHARED / STANDARD, "business-discovery", STANDARD), set())
        self.assertNotIn("references/audience-copy.md", bd)

    def test_superseded_oral_presenter_stance_is_gone_from_entry_points(self):
        for path in (OWN / "SKILL.md", SRC / "report-audit" / "SKILL.md", PROJECT / "SKILL.md",
                     SHARED / "references" / "audience-copy.md", SHARED / STANDARD,
                     PROJECT / "tools" / "package-entries" / "business-discovery.md"):
            text = path.read_text(encoding="utf-8")
            for phrase in SUPERSEDED:
                with self.subTest(path=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_voice_lint_flags_each_category_and_spares_clean_written_copy(self):
        cases = {
            "first_person": "我们建议本周完成核对",
            "addresses_audience": "请您本周四前拍板",
            "colloquial": "把数据掰开看，问题就清楚了吧。",
            "empty_slogan": "持续赋能业务，形成闭环",
            "coaching_narration": "此处强调预算上限",
        }
        for category, text in cases.items():
            with self.subTest(category=category):
                self.assertIn(category, {f["category"] for f in voice_flags([text])})
        clean = ["本周四 17:00 前确定默认合并规则，下周三按期割接",
                 "需确定事项：华东区客户默认合并规则", "我国现行标准与我司制度一致", "自我小结"]
        self.assertEqual(voice_flags(clean), [])

    def test_copy_budget_reports_voice_flags_for_slides_and_notes(self):
        doc = {"pages": [{"id": "p1", "kind": "layout", "notes": "请您看一下这页。", "blocks": [
            {"id": "h", "block": "slide_header", "title": "我们认为风险可控"},
            {"id": "f", "block": "source_footer", "text": "来源：请您核对。"}]}]}
        page = copy_budget(doc)["pages"][0]
        self.assertEqual({f["category"] for f in page["voice_flags"]}, {"first_person"})
        self.assertEqual({f["category"] for f in page["notes_voice_flags"]}, {"addresses_audience"})
        self.assertEqual(copy_budget(doc)["voice_flagged_pages"], ["p1"])

    def test_argument_diagram_blocks_compile_and_guard_facts(self):
        expected_diagrams = {
            "status_track", "fork_paths", "interval_timeline", "composition_bar",
            "process_flow", "swimlane_flow", "step_sequence", "sequence_diagram", "fishbone_cause",
            "gantt_roadmap", "workstream_roadmap", "chevron_flow", "porter_value_chain",
            "house_pillars", "architecture_frame", "business_capability_map", "entity_topology", "org_chart", "mind_map",
            "tree_diagram", "decision_tree", "pyramid_tiers", "onion_layers", "cycle_loop",
            "quadrant_matrix", "value_matrix", "dimension_compare", "relationship_matrix",
            "funnel_flow", "venn_overlap", "bridge_gap",
            "as_is_to_be", "decision_ask", "form_template", "triage_flow",
            "state_transition", "small_multiples",
            "raci_matrix", "swot_grid", "risk_heatmap", "maturity_ladder", "okr_cascade",
            "service_blueprint", "vsm_flow", "kanban_board", "option_cards", "pros_cons_balance",
            "organic_split_focus", "milestone_wave", "issue_tree", "bpmn_gateway_flow",
            "causal_loop", "executive_dashboard", "governance_escalation", "data_lineage_flow",
            "kappa_flow_track", "radial_focus_map", "convergent_funnel_arc", "spatial_zone_canvas", "digital_tree",
            "chat_dialogue", "folder_anatomy", "two_phase_loop",
            "anchor_feature_grid", "equation_synthesis", "bipolar_watershed",
        }
        self.assertEqual(DIAGRAM_BLOCKS, expected_diagrams)
        for name in DIAGRAM_BLOCKS:
            with self.subTest(block=name):
                node = lower_ui_block(UI_BLOCKS[name]["example"])
                self.assertEqual(node["element"]["type"], "canvas_svg")
                self.assertGreater(node["aspect_ratio"], 1.0)
                self.assertTrue(node["element"]["svg"].startswith("<svg"))
        with self.assertRaisesRegex(TemplateInputError, "shorten"):
            lower_ui_block({"id": "t", "block": "status_track", "items": [
                {"label": "一个非常非常长而且完全无法在槽位里放下的里程碑名称需要缩短", "status": "done"},
                *[{"label": f"事项{i}", "status": "done"} for i in range(6)],
                {"label": "清洗", "status": "risk"}]})
        with self.assertRaisesRegex(TemplateInputError, "sum"):
            lower_ui_block({"id": "c", "block": "composition_bar", "total": 100,
                            "parts": [{"label": "甲", "value": 40}, {"label": "乙", "value": 50}]})
        with self.assertRaisesRegex(TemplateInputError, "time order"):
            lower_ui_block({"id": "l", "block": "interval_timeline", "events": [
                {"offset": 3, "label": "周三"}, {"offset": 1, "label": "周一"}]})
        with self.assertRaisesRegex(TemplateInputError, "done / active / risk"):
            lower_ui_block({"id": "s", "block": "status_track", "items": [
                {"label": "甲", "status": "ok"}, {"label": "乙", "status": "done"}, {"label": "丙", "status": "done"}]})

    def test_diagram_deck_builds_and_audit_checklist_carries_copy_review(self):
        with tempfile.TemporaryDirectory(prefix="report-standard-") as tmp:
            root = Path(tmp)
            expected_ids = [f"p{i}" for i in range(1, len(DIAGRAM_BLOCKS) + 1)]
            pages = []
            for idx, name in enumerate(sorted(DIAGRAM_BLOCKS), 1):
                pages.append({"id": f"p{idx}", "kind": "layout", "notes": "请您关注本页。", "blocks": [
                    {"id": f"h{idx}", "block": "slide_header", "title": f"论点 {idx}：结论先行"},
                    UI_BLOCKS[name]["example"],
                    {"id": f"f{idx}", "block": "source_footer", "text": "来源：合成样例。"}]})
            author = {"schema_version": "0.1", "project_id": "standard-diagrams", "revision": 1,
                      "brief": {"audience": "评审组", "palette_id": "classic"}, "sources": [], "facts": {},
                      "pages": pages}
            from presentation_library import profile_identity
            author["brief"]["design_profile"] = profile_identity()
            (root / "author.json").write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            run = subprocess.run([sys.executable, "-X", "utf8", "-B", str(ENGINE), "build", "--for-audience",
                                  "--input", "author.json", "--output", "built", "--geometry-policy", "computed",
                                  "--pptx", "report.pptx"], cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            result = json.loads(run.stdout)
            self.assertEqual(result["check_status"], "pass")
            self.assertEqual(result["copy_budget"]["standard"], STANDARD)
            self.assertEqual(result["copy_budget"]["exceeds_user_200_pages"], [])
            final_budget = copy_budget(author, pptx_path=root / "report.pptx")
            self.assertTrue(final_budget["rendered_pptx_counted"])
            self.assertEqual([page["page_id"] for page in final_budget["pages"]], expected_ids)
            for page in final_budget["pages"]:
                if not page["verbatim_artifact"]:
                    self.assertLessEqual(page["rendered_pptx_chars"], 200, page["page_id"])
            self.assertEqual(sorted(result["copy_budget"]["voice_flagged_pages"]), sorted(expected_ids))
            checklist = json.loads((root / "built" / "validation" / "audit-checklist.json").read_text(encoding="utf-8"))
            self.assertEqual(checklist["writing_standard"], STANDARD)
            self.assertTrue(all("copy_review" in p for p in checklist["pages"]))
            # Every built diagram example itself (excluding the intentionally injected notes) must be voice-clean
            for pg in checklist["pages"]:
                self.assertEqual(pg["copy_review"]["voice_flags"], [], f"{pg['page_id']} example has voice_flags: {pg['copy_review']['voice_flags']}")
            self.assertEqual(sorted(checklist["voice_flagged_pages"]), sorted(expected_ids))
            project = json.loads((root / "built" / "inputs" / "presentation.project.json").read_text(encoding="utf-8"))
            self.assertTrue(project["pages"])

    def test_shipped_example_body_is_clean_written_register(self):
        example = (SHARED / "assets" / "examples" / "report-proposal.md").read_text(encoding="utf-8")
        body = example.split("## 逐页内容", 1)[1].split("## 来源与教学说明", 1)[0]
        self.assertEqual(voice_flags(body.splitlines()), [])


if __name__ == "__main__":
    unittest.main()
