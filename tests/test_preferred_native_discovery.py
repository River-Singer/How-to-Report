"""Real shipped source page discovery, owner routing and capability boundaries."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SKILL = PROJECT / "skill-src/how-to-report"
sys.path.insert(0, str(SKILL / "scripts"))

from presentation_library import library
from presentation_native_catalog import list_native_assets
from presentation_selection import SCENARIOS, PREFERRED_NATIVE_PAGE, selection_metadata
from presentation_storybook import build_storybook, _native_records
import test_presentation_storybook as storybook_tests

js_data = storybook_tests.js_data


class PreferredNativeDiscoveryTests(unittest.TestCase):
    def test_exact_preference_preserves_other_ranks_and_source_capability(self):
        for kind in ("page", "native-page"):
            record = {"id": PREFERRED_NATIVE_PAGE, "kind": kind}
            metadata = selection_metadata(record)
            self.assertEqual({r["rank"] for r in metadata["selection_priority"].values()}, {-2})
            self.assertEqual(metadata["topology_complexity"]["layout_scope"], "whole-page")
        cases = [
            ({"id": "design.gantt/annual-12", "kind": "template-design", "family": "gantt"}, [-1, 1, 1]),
            ({"id": "template.gantt/annual-12", "kind": "template", "family": "gantt"}, [3, 3, 3]),
            ({"id": "native:business-blue:p0256:page", "kind": "page"}, [0, 1, 1]),
            ({"id": "wireframe.A", "kind": "wireframe"}, [1, 1, 1]),
            ({"id": "component.topology", "kind": "component"}, [2, 0, 0]),
            # Merely claiming a source ID is not a validated computed derivation.
            ({"id": "design.claimed", "kind": "template-design", "source_page_id": PREFERRED_NATIVE_PAGE}, [-1, 1, 1]),
        ]
        for record, expected in cases:
            self.assertEqual([selection_metadata(record)["selection_priority"][s]["rank"] for s in SCENARIOS], expected)
        page = library(identifier=PREFERRED_NATIVE_PAGE)
        self.assertEqual(page["presentation_role"], "source-native")
        self.assertFalse(page["automatic_reflow"])
        self.assertEqual(page["invocation"]["mode"], "native")
        self.assertEqual(page["invocation"]["request"], {"asset_ids": [PREFERRED_NATIVE_PAGE], "texts": {}})
        self.assertEqual(page["contract"]["slide_number"], 250)
        self.assertEqual(len(page["contract"]["capabilities"]["text_slots"]), 113)
        self.assertEqual(page["source_sha256"], "4a83d9afa5966861e7fc08db077ebc1ba71d3e678f0814d947615578d6bd6b72")
        summary = library(kind="native-page", layer="visual-reference", executable=True)
        self.assertEqual([r["id"] for r in summary["items"]], [PREFERRED_NATIVE_PAGE])
        self.assertNotIn("text_slots", summary["items"][0]["capabilities"])
        self.assertEqual(library(limit=1)["items"][0]["id"], PREFERRED_NATIVE_PAGE)
        native_default = list_native_assets()
        self.assertEqual([r["id"] for r in native_default["items"]], [PREFERRED_NATIVE_PAGE])
        native_all = list_native_assets(include_hidden=True)
        self.assertEqual(native_all["total"], 39)
        self.assertEqual(sum(not r["visible_default"] for r in native_all["items"]), 38)
        for preview in page["preview_refs"]:
            self.assertEqual(preview["scope"], "package")
            self.assertFalse(Path(preview["ref"]).is_absolute())
            self.assertTrue((SKILL / preview["ref"]).is_file())

    def test_normal_storybook_merges_owners_without_duplicate_builtin_and_copies_preview(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            external, originals, _ = storybook_tests.StorybookTests().fixture(root)
            records = list(_native_records(external))
            owners = {r["id"]: r["invocation"]["catalog"] for r in records}
            self.assertIsNone(owners[PREFERRED_NATIVE_PAGE])
            self.assertEqual(Path(owners[originals[0]["id"]]), external.resolve() / "catalog.json")
            output = root / "site"
            receipt = build_storybook(external, output, chart_previews=False)
            index = js_data(output / "data/index.js")
            self.assertEqual(sum(r["id"] == PREFERRED_NATIVE_PAGE for r in index["items"]), 1)
            detail = next(r for chunk in sorted((output / "data").glob("chunk-*.js"))
                          for r in js_data(chunk) if r["id"] == PREFERRED_NATIVE_PAGE)
            self.assertEqual(detail["invocation"]["catalog"], owners[PREFERRED_NATIVE_PAGE])
            self.assertEqual(detail["mode"], "source-native")
            self.assertFalse(detail["capabilities"]["automatic_reflow"])
            self.assertEqual(detail["selection_priority"]["daily-report"]["rank"], -2)
            self.assertTrue((output / detail["preview"]["image"]).is_file())
            native = next(r for r in records if r["id"] == PREFERRED_NATIVE_PAGE)
            self.assertEqual(hashlib.sha256((output / detail["preview"]["image"]).read_bytes()).digest(),
                             hashlib.sha256(Path(native["preview"]["image"]).read_bytes()).digest())
            self.assertEqual(receipt["counts"]["native-page"], 2)
            # Explicit narrow export retains the historical no-builtin contract.
            narrow = build_storybook(external, root / "narrow", include_builtin=False)
            self.assertEqual(narrow["asset_count"], 2)

    def test_default_storybook_discovers_shipped_page_without_external_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            receipt = build_storybook(None, output, chart_previews=False)
            index = js_data(output / "data/index.js")
            self.assertEqual(receipt["counts"]["native-page"], 1)
            self.assertEqual(sum(r["id"] == PREFERRED_NATIVE_PAGE for r in index["items"]), 1)
            self.assertIsNone(index["catalog"])

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright is required for browser discovery")
    def test_browser_prefers_real_source_page_and_shows_native_request(self):
        from playwright.sync_api import expect, sync_playwright
        from presentation_wireframes import wireframe_catalog
        from presentation_library import asset_layer
        records = list(_native_records())
        self.assertEqual(len(records), 39)
        self.assertEqual(sum(not r["visible_default"] for r in records), 38)
        wireframe = wireframe_catalog()[0]
        records.append({**wireframe, "label": wireframe["purpose"],
                        "asset_layer": asset_layer(wireframe["kind"]), **selection_metadata(wireframe)})
        with tempfile.TemporaryDirectory() as directory, sync_playwright() as runtime:
            if not Path(runtime.chromium.executable_path).is_file():
                self.skipTest("Playwright Chromium is not installed")
            output = Path(directory) / "site"
            build_storybook(None, output, include_builtin=False, extra_records=records)
            browser = runtime.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.goto((output / "index.html").as_uri(), wait_until="networkidle")
                expect(page.locator("#cards article.card")).to_have_count(2)
                first = page.locator("#cards article.card").first
                expect(first).to_contain_text("第 250 页")
                first.get_by_role("button", name="查看详情").click()
                expect(page.locator("#detail-id")).to_have_text(PREFERRED_NATIVE_PAGE)
                image = page.locator("#detail-preview svg image")
                expect(image).to_be_visible()
                self.assertEqual(image.evaluate("e => new Promise((resolve,reject) => {const i=new Image();"
                                                "i.onload=()=>resolve(i.naturalWidth);i.onerror=reject;"
                                                "i.src=e.getAttribute('href');})"), 1600)
                self.assertTrue(image.get_attribute("href").startswith("media/"))
                expect(page.locator("#command")).to_contain_text("catalog-build --request")
                self.assertNotIn("--catalog", page.locator("#command").text_content())
                self.assertNotIn("--geometry-policy computed", page.locator("#command").text_content())
                expect(page.locator("#limitations")).to_contain_text("不自动重排")
                request = json.loads(page.locator("#request").input_value())
                self.assertEqual(request["asset_ids"], [PREFERRED_NATIVE_PAGE])
                self.assertEqual(len(request["texts"][PREFERRED_NATIVE_PAGE]), 113)
            finally:
                browser.close()

    @unittest.skipUnless(shutil.which("node"), "Node is needed for the browser command boundary")
    def test_browser_native_commands_use_detail_owner_or_selection_union(self):
        # Execute the actual command function in an isolated JS context; no DOM/geometry reimplementation.
        script = (SKILL / "assets/storybook/storybook.js").read_text(encoding="utf-8")
        command = script[script.index("  function quote("):script.index("  function setRequest(")]
        fixture = r"""
const assert=require('node:assert/strict');
let data={cli:'installed/report_engine.py',catalog:'external/catalog.json'};
let current={id:'native:test:p0001:page',invocation:{catalog:null}};
COMMAND
assert.doesNotMatch(command('native'),/--catalog|CATALOG/);
assert.match(command('native',true),/--catalog "external\/catalog.json"/);
current.invocation.catalog='external/catalog.json';
assert.match(command('native'),/--catalog "external\/catalog.json"/);
data.catalog=null;
assert.doesNotMatch(command('native',true),/--catalog|CATALOG/);
current=null;
assert.doesNotMatch(command('native'),/--catalog|CATALOG/);
assert.match(command('native'),/ catalog-build --request request.json --pptx result.pptx/);
""".replace("COMMAND", command)
        result = subprocess.run(["node", "-e", fixture], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
