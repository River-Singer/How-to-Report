"""Normal export and real browser search must expose the registered design recipes."""
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skill-src/how-to-report/scripts"))

from presentation_storybook import _builtin_records, build_storybook
from presentation_grid_planner import grid_pattern_catalog
from presentation_wireframes import wireframe_catalog
from report_ppt import DEFAULT_TEMPLATE
from presentation_source_designs import withdrawn_source_designs
ACTIVE_TEMPLATE_COUNT = 170 - len(withdrawn_source_designs())


@unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright is required for actual browser search")
class StorybookSearchTests(unittest.TestCase):
    def test_exported_design_role_is_searchable_and_opens_matching_recipe_requests(self):
        from playwright.sync_api import expect, sync_playwright
        expected = {"editorial-pillars", "stage-ribbon", "capability-platform", "report-with-actions"}
        records = list(_builtin_records(DEFAULT_TEMPLATE))
        self.assertEqual(sum(r.get("presentation_role") == "designed-composition" for r in records), len(expected))
        self.assertEqual(sum(r.get("presentation_role") == "structural-template" for r in records), ACTIVE_TEMPLATE_COUNT)
        self.assertTrue(any(r["kind"] == "icon" for r in records))
        self.assertTrue(any(r["kind"] == "chart" for r in records))
        with tempfile.TemporaryDirectory(prefix="storybook-search-") as temporary:
            output = Path(temporary) / "site"
            build_storybook(None, output, include_builtin=False, extra_records=records)
            with sync_playwright() as runtime:
                if not Path(runtime.chromium.executable_path).is_file():
                    self.skipTest("Playwright Chromium is not installed")
                browser = runtime.chromium.launch(headless=True)
                try:
                    page = browser.new_page()
                    page.goto((output / "index.html").as_uri(), wait_until="networkidle")
                    expect(page.locator("#cards article.card").first.locator(".badges")).to_contain_text("可用设计")
                    first_badges = page.locator("#cards article.card .badges").all_text_contents()[:3]
                    for label in ("可用设计", "组合方案", "数据图表"):
                        self.assertTrue(any(label in badges for badges in first_badges), first_badges)
                    page.locator("#asset-layer").select_option("wireframe")
                    structures = {r["id"]: r["kind"] for r in [*grid_pattern_catalog(), *wireframe_catalog()]}
                    self.assertIn("wireframe.annotated-figure", structures)
                    expect(page.locator("#results")).to_have_text(re.compile(rf"^找到 {len(structures)} 项"))
                    for identifier, kind in structures.items():
                        page.locator("#search").fill(identifier)
                        expect(page.locator("#cards article.card")).to_have_count(1)
                        label = next(r["label"] for r in records if r["id"] == identifier)
                        expect(page.locator("#cards h2")).to_have_text(label)
                        page.locator("#cards").get_by_role("button", name="查看详情").click()
                        expect(page.locator("#detail-id")).to_have_text(identifier)
                        if kind == "wireframe":
                            expect(page.locator("#command")).to_contain_text("wireframe-compose")
                            expect(page.locator("#command")).to_contain_text("production-lock")
                            request = json.loads(page.locator("#request").input_value())
                            self.assertEqual(request["wireframe_request_version"], "0.1")
                            self.assertEqual(request["pages"][0]["wireframe"], identifier)
                            if identifier == "wireframe.annotated-figure":
                                bound = request["pages"][0]["bindings"]
                                self.assertEqual(bound["figure"]["element"]["chart_type"], "doughnut")
                                self.assertEqual(bound["annotation"]["element"]["type"], "text")
                                self.assertEqual(bound["context"]["layout"]["metadata"]["template_design_source"]["id"],
                                                 "design.parallel/columns-2")
                        else:
                            expect(page.locator("#command")).to_contain_text("grid-compose")
                        page.locator("#close-detail").click()
                    page.locator("#asset-layer").select_option("design-token")
                    page.locator("#search").fill("")
                    expect(page.locator("#results")).to_have_text(re.compile(r"^找到 2 项"))
                    expect(page.locator("#cards article.card")).to_have_count(2)
                    expect(page.locator("#cards")).to_contain_text("Classic · 经典")
                    expect(page.locator("#cards")).to_contain_text("全局文字规范 · report-14pt")
                    # Cards use readable labels; verify exact IDs through real
                    # search and the selected detail contract, not hidden text.
                    for identifier in ("palette.classic", "profile.report-14pt"):
                        page.locator("#search").fill(identifier)
                        expect(page.locator("#cards article.card")).to_have_count(1)
                        # Two successive searches may both return one card;
                        # wait for the debounced query to replace its identity.
                        label = next(record["label"] for record in records if record["id"] == identifier)
                        expect(page.locator("#cards h2")).to_have_text(label)
                        page.locator("#cards").get_by_role("button", name="查看详情").click()
                        expect(page.locator("#detail-id")).to_have_text(identifier)
                        contract = json.loads(page.locator("#contract").text_content())
                        self.assertEqual(contract["id"], identifier)
                        if identifier == "palette.classic":
                            self.assertEqual(contract["categorical"], ["#333F48", "#0077C8", "#A6BBC8", "#FFC72C", "#CB333B", "#84BD00"])
                        page.locator("#close-detail").click()
                    page.locator("#search").fill("")
                    page.locator("#asset-layer").select_option("")
                    expect(page.locator("#inventory-note")).to_contain_text("不重复算独立设计")
                    page.locator("#search").fill("design.parallel/columns-2")
                    expect(page.locator("#results")).to_have_text(re.compile(r"^找到 1 项"))
                    expect(page.locator("#cards")).to_contain_text("template.parallel/columns-2")
                    page.locator("#cards").get_by_role("button", name="查看详情").click()
                    expect(page.locator("#command")).to_contain_text("design-compose")
                    expect(page.locator("#command")).to_contain_text("design-block")
                    expect(page.get_by_role("button", name="下载模块请求")).to_be_visible()
                    page.locator("#close-detail").click()
                    page.locator("#search").fill("design.source-house/page-01")
                    expect(page.locator("#results")).to_have_text(re.compile(r"^找到 1 项"))
                    expect(page.locator("#cards")).to_contain_text("template.source-house/page-01")
                    page.locator("#cards").get_by_role("button", name="查看详情").click()
                    expect(page.locator("#command")).to_contain_text("--template derived-template build")
                    page.locator("#close-detail").click()
                    page.locator("#search").fill("DESIGNED-COMPOSITION")
                    expect(page.locator("#results")).to_have_text(re.compile(rf"^找到 {len(expected)} 项"))
                    self.assertEqual(page.locator("#cards article.card").count(), len(expected))
                    found = set()
                    for index in range(len(expected)):
                        page.locator("#cards article.card").nth(index).get_by_role("button", name="查看详情").click()
                        page.locator("#detail").wait_for(state="visible")
                        request = json.loads(page.locator("#request").input_value())
                        self.assertEqual(len(request["pages"]), 1)
                        found.add(request["pages"][0]["recipe"])
                        page.locator("#close-detail").click()
                    self.assertEqual(found, expected)
                    page.locator("#search").fill("structural-template")
                    expect(page.locator("#results")).to_have_text(re.compile(rf"^找到 {ACTIVE_TEMPLATE_COUNT} 项"))
                    self.assertEqual(page.locator("#cards article.card").count(), 24)
                    # The narrow index must retain useful selection guidance too.
                    selected = next(r for r in records if r.get("presentation_role") == "designed-composition")
                    guidance = selected["selection_guidance"].split("；")[0]
                    page.locator("#search").fill(guidance)
                    expect(page.locator("#results")).to_have_text(re.compile(rf"^找到 {len(expected)} 项"))
                    page.locator("#search").fill("结构基础候选")
                    expect(page.locator("#results")).to_have_text(re.compile(rf"^找到 {ACTIVE_TEMPLATE_COUNT} 项"))
                    page.locator("#search").fill("no-such-design-role-0116")
                    expect(page.locator("#results")).to_have_text(re.compile(r"^找到 0 项"))
                    self.assertEqual(page.locator("#cards article.card").count(), 0)
                finally:
                    browser.close()


if __name__ == "__main__":
    unittest.main()
