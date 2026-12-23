"""Exercise declaration -> measured author -> build through the public draft entry."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

SRC = Path(__file__).resolve().parents[1] / "skill-src"
SCRIPTS = SRC / "how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(SRC / "shared/scripts")]

from presentation_library import profile_identity
from presentation_palette import contrast_ratio, palette_color
from presentation_preflight import preflight_document
from presentation_storyline_bridge import compile_storyline_to_author, storyline_template
from presentation_ui_blocks import UI_BLOCKS, _diagram_block, lower_ui_block
from presentation_ui_styles import recommend_visual_skin
from report_ppt import load_template


def intent():
    primary = dict(id="flow", block="process_flow", focus_role="focal", focus_tag="处理步骤",
                   nodes=[dict(id="intake", label="登记"), dict(id="audit", label="复核"),
                          dict(id="archive", label="归档")],
                   edges=[{"from": "intake", "to": "audit"}, {"from": "audit", "to": "archive"}])
    table = dict(id="records", block="evidence_table", heading="分组明细",
                 focus_role="context", focus_tag="复核记录",
                 columns=["小组", "已登记", "已复核"], rows=[["甲", "20", "16"], ["乙", "10", "7"]])
    blocks = [dict(id="header", block="slide_header", kicker="处理进度", title="登记与复核",
                   takeaway="已登记30项，其中23项完成复核"),
              dict(id="pair", block="auto_layout", items=[primary, table]),
              dict(id="source", block="source_footer", text="来源：合成测试")]
    page = dict(id="check", kind="layout", section="main", job="区分处理步骤", intent="analysis", blocks=blocks)
    return dict(schema_version="0.1", project_id="sample", revision=1, brief={"audience": "工作组"}, pages=[page])


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class AutoLayoutEntryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def cli(self, *args, valid=True):
        cp = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "report_engine.py"), *args],
                            cwd=self.root, capture_output=True, encoding="utf-8", check=False)
        self.assertEqual(cp.returncode, 0 if valid else 1, cp.stderr or cp.stdout)
        return json.loads(cp.stdout if valid else cp.stderr)

    def test_saved_author_relocates_sources_and_preserves_measure_build_contract(self):
        source = self.root / "input"
        source.mkdir()
        ledger = source / "ledger.txt"
        ledger.write_bytes(b"20 16\n10 7\n")
        document = intent()
        document["sources"] = [dict(id="ledger", revision=1, binding=dict(
            kind="local", ref=ledger.name, sha256=hashlib.sha256(ledger.read_bytes()).hexdigest()))]
        request = source / "intent.json"
        request.write_text(json.dumps(document), encoding="utf-8")
        result = self.cli("draft", "--auto-layout", request, "--output", "draft/author.json",
                          "--report", "draft/layout.json")
        self.assertEqual(result["asset_root"], str(source.resolve()))
        output = Path(result["output"])
        authored = read(output)
        self.assertEqual(read(request), document)
        self.assertEqual(Path(authored["sources"][0]["binding"]["ref"]), ledger.resolve())
        group = authored["pages"][0]["blocks"][1]
        self.assertIn(group["block"], {"split", "stack"})
        self.assertEqual(group["items"], document["pages"][0]["blocks"][1]["items"])
        report = read(Path(result["report"]))
        self.assertEqual(group["block"], report["pages"][0]["choice"]["block"])
        measured = self.cli("measure", "--input", output, "--assets", source)
        self.assertTrue(measured["valid"])
        self.assertEqual(measured["input_sha256"], report["author_sha256"])
        self.assertFalse(measured["copy_budget"]["voice_flagged_pages"])
        self.assertFalse(measured["copy_budget"]["exceeds_user_200_pages"])
        built = self.cli("build", "--geometry-policy", "computed", "--input", output,
                         "--assets", source, "--output", "built")
        for field in ("body_underfill_pages", "rendered_svg_over_200_pages"):
            self.assertEqual(measured["copy_budget"][field], built["copy_budget"][field])

    def test_failure_publishes_diagnostics_only_and_previous_outputs_cannot_be_reused(self):
        document = intent()
        document["pages"][0]["blocks"][1]["items"][0]["orientation"] = "vertical"
        path = self.root / "intent.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        args = ("draft", "--auto-layout", path, "--output", "author.json")
        self.assertIn("--report", self.cli(*args, valid=False)["error"])
        self.assertIn("another draft mode", self.cli(*args, "--report", "r.json", "--init", valid=False)["error"])
        self.assertIn("distinct", self.cli(*args, "--report", "author.json", valid=False)["error"])
        self.assertIn("outside", self.cli(*args, "--report", SCRIPTS / "unsafe-report.json", valid=False)["error"])
        report = self.root / "r.json"
        self.assertFalse(report.exists())
        self.assertIn("orientation", self.cli(*args, "--report", report, valid=False)["error"])
        self.assertFalse(read(report)["valid"])
        previous = report.read_bytes()
        self.assertIn("exists", self.cli(*args, "--report", report, valid=False)["error"])
        self.assertIn("orientation", self.cli(*args, "--report", "r2.json", "--prior-report", report,
                                              valid=False)["error"])
        self.assertEqual(report.read_bytes(), previous)
        self.assertFalse((self.root / "author.json").exists())

    def test_measure_page_filters_all_page_id_lists(self):
        document = intent()
        page = document["pages"][0]
        page["blocks"][1] = deepcopy(UI_BLOCKS["chevron_flow"]["example"])
        document["pages"].append(dict(id="other", kind="layout", section="backup", intent="analysis",
                                      blocks=[dict(id="other-copy", block="callout_banner", text="过量明细" * 80)]))
        path = self.root / "author.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        partial = self.cli("measure", "--input", path, "--page", "check")["copy_budget"]
        self.assertEqual([p["page_id"] for p in partial["pages"]], ["check"])
        self.assertEqual((partial["main_page_count"], partial["backup_page_count"]), (1, 0))
        for key, ids in partial.items():
            if key.endswith("_pages"):
                self.assertNotIn("other", ids, key)


class AutoLayoutRoleTests(unittest.TestCase):
    def test_every_focus_wrapper_reserves_its_width_once(self):
        doc = intent()
        context = dict(id="steps", block="chevron_flow", focus_role="context",
                       stages=[dict(title=s) for s in ("预约", "到店", "验收", "回访")])
        track = dict(id="review", block="status_track", focus_role="focal", items=[
            dict(label=s, note="待核", status="risk" if i < 2 else "active")
            for i, s in enumerate(("订单", "凭证", "质检", "意见"))])
        pair = doc["pages"][0]["blocks"][1]
        pair.update(block="stack", items=[context, track])
        # Before the fix the track was measured at 1164.4 for a slot of 1160.
        result = preflight_document(doc)["pages"][0]
        self.assertTrue(result["valid"], result.get("error"))
        frames = {node["id"]: node["frame"] for node in result["layout"]["nodes"]}
        self.assertLessEqual(frames["review--inner"][2], frames["review--body"][2])
        for container, expected in ((pair, [1152, 1160]), (dict(pair, block="split", ratios=[3, 2]), [663, 441])):
            node = lower_ui_block(container, load_template()[2], slot_width=1180)
            widths = []
            for wrapper in node["children"]:
                inner = wrapper["children"][-1]["children"][0]
                svg = ET.fromstring(inner["element"]["svg"])
                widths.append(int(svg.get("viewBox").split()[2]))
            self.assertEqual(widths, expected)

    def test_palette_fallback_respects_custom_roles_and_existing_theme_slots(self):
        tokens = load_template()[2]
        self.assertEqual(palette_color(tokens, "accentSurface"), "#F2F2F2")
        tokens["color"]["roles"]["accentSurface"] = "lt2"
        self.assertIsNone(palette_color(tokens, "accentSurface"))
        tokens["theme"]["slots"]["muted"] = "#555555"
        self.assertIsNone(palette_color(tokens, "muted"))
        tokens["color"]["palette"] = {"roles": {"accentSurface": "#FAFAFA"}}
        self.assertEqual(palette_color(tokens, "accentSurface"), "#FAFAFA")
        self.assertIsNone(palette_color(tokens, "unregistered"))
        for name in ("hub_spoke", "risk_mitigation_rows"):
            document = intent()
            document["pages"][0]["blocks"][1] = deepcopy(UI_BLOCKS[name]["example"])
            result = preflight_document(document)["pages"][0]
            self.assertTrue(result["valid"], result.get("error"))

    def test_kicker_and_tags_are_labels_while_the_claim_stays_body(self):
        def roles(*, svg, **kwargs):
            return {node.get("id"): (node.get("data-htr-text-role"), float(node.get("font-size")))
                    for node in ET.fromstring(svg).iter() if node.tag.endswith("}text")}

        for profile, tag_role in ((None, "caption"), (profile_identity(), "labelStrong")):
            document = intent()
            if profile:
                document["brief"]["design_profile"] = profile
            document["pages"][0]["blocks"][1]["block"] = "stack"
            result = preflight_document(document, page_observer=roles)["pages"][0]
            self.assertTrue(result["valid"], result.get("error"))
            measured = result["measurement"]
            self.assertEqual(measured["header--kicker"], (tag_role, 13))
            self.assertEqual(measured["flow--ftag"], (tag_role, 14))
            self.assertEqual(measured["records--ftag"], (tag_role, 13))
            self.assertEqual(measured["header--takeaway"], ("body", 18.67 if profile else 16))

    def test_suggest_composition_without_inserting_sample_pairs_or_geometry(self):
        for claim, focus, context in (("月度销售趋势，配合项目里程碑时间轴", "chart.line", "ui.interval_timeline"),
                                      ("上方 KPI 指标卡，下方泳道流程图", "ui.swimlane_flow", "ui.kpi_strip")):
            story = storyline_template()
            story["pages"][1] = dict(id="test", role="evidence", title="主题", claim=claim,
                                     source="资料", logic_relation="", evidence_summary="")
            author, report = compile_storyline_to_author(story)
            advice = report["pages"][1]["composition_suggestion"]
            self.assertEqual(advice["status"], "requires_bound_data")
            self.assertIn(focus, advice["focal"])
            self.assertEqual(context, advice["context"])
            self.assertIn("draft --auto-layout", advice["next_step"])
            self.assertFalse({"ratios", "ready_split_skeleton", "ready_blocks_skeleton"}.intersection(advice))
            self.assertNotIn(author["pages"][1]["blocks"][1]["block"], {"split", "stack", "auto_layout"})

    def test_scene_context_is_preserved_on_both_skin_routes(self):
        story = storyline_template()
        story.update(audience="读者", decision_goal="核查", scene_brief={
            "audience_relation": "external_advisory_review",
            "decision_task": "独立审阅指标口径与抽查记录完整性，判断证据支持强度", "medium": "async_read"})
        for hint in ("", "ui.evidence_table"):
            story["pages"][1] = dict(id="test", role="argument", title="证据清单表", claim="证据清单表",
                                     visual_hint=hint, source="数据", evidence_summary="数据", logic_relation="多项")
            author, report = compile_storyline_to_author(story)
            self.assertEqual(author["pages"][1]["blocks"][1]["table_style"], "full_grid_white")
            self.assertEqual(report["pages"][1]["deck_skin_lock_next"], {"table_style": "full_grid_white"})

    def test_skin_memory_only_updates_the_rendered_family(self):
        lock = {"card_style": "solid_outline_white"}
        flow = recommend_visual_skin("ui.swimlane_flow", "跨部门流程交接", deck_skin_lock=lock)
        updated = flow["deck_skin_lock_next"]
        self.assertEqual(updated, {**lock, "flow_style": flow["recommended_skin"]})
        chart = recommend_visual_skin("chart.line", "销售趋势", deck_skin_lock=updated)
        self.assertEqual(chart["deck_skin_lock_next"], updated)
        self.assertEqual(lock, {"card_style": "solid_outline_white"})

    def test_native_milestone_skin_only_applied_once_and_headers_remain_legible(self):
        compiler = _diagram_block("milestone_wave")
        spec = UI_BLOCKS["milestone_wave"]["example"]
        tokens = load_template()[2]

        def svg(**overrides):
            return compiler("wave", dict(spec, **overrides), tokens)["element"]["svg"]

        self.assertEqual(svg(), svg(card_style="top_accent_white"))
        self.assertEqual(svg(), svg(style_variant="top_accent_white"))
        dark = ET.fromstring(svg(card_style="dark_header_body"))
        heads = [r for r in dark.findall(".//{*}rect") if r.get("height") == "28.0"]
        phases = {m["phase"] for m in spec["milestones"]}
        labels = [t for t in dark.findall(".//{*}text") if t.text in phases]
        self.assertEqual(len(heads), len(phases))
        self.assertEqual(len(labels), len(heads))
        for head, label in zip(heads, labels):
            self.assertGreaterEqual(contrast_ratio(head.get("fill"), label.get("fill")), 4.5)


if __name__ == "__main__":
    unittest.main()
