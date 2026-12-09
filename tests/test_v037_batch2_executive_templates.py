"""Tests for v0.37 Batch 2: 6 Executive Body Page Skeleton Templates (19 -> 25)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from presentation_executive_templates import EXECUTIVE_PAGE_TEMPLATES, executive_page_template_catalog  # noqa: E402
from presentation_semantic_compiler import clear_compiler_caches, load_asset_registry  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402

P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


class V037Batch2ExecutiveTemplateTests(unittest.TestCase):
    def test_01_all_6_executive_templates_registered_and_routed(self):
        clear_compiler_caches()
        cat = executive_page_template_catalog()
        self.assertEqual(len(cat), 6)
        reg = load_asset_registry()
        self.assertEqual(reg["counts"]["page_template"], 25)

        probes = [
            ("左图右结论 65/35 黄金双栏展示高算力分布与结论", "design.split/chart-left-insight-right"),
            ("左一右三 1+3论证金字塔骨架呈现核心主张与三条论据", "design.split/asymmetric-1-plus-3"),
            ("左表右批注展示分级限额表格重点解读", "design.table/annotated-focus"),
            ("高管一页纸决策摘要呈现指标、方案与拍板事项", "design.summary/exec-one-pager"),
            ("改造前后对比加量化收益对比页展示优化成效", "design.case/before-after-metric"),
            ("季度分轨路线图展示三条业务轨协同推进节奏", "design.timeline/roadmap-banded"),
        ]
        for query, expected_tid in probes:
            res = route_visual(query)
            top = res["primary_recommendation"]
            self.assertEqual(top["target"], "ui.template_design", f"query={query!r} got {top}")
            self.assertEqual(top.get("template_id"), expected_tid, f"query={query!r} got {top}")

    def test_02_all_6_executive_templates_build_to_native_pptx_zero_raster(self):
        pages = []
        for idx, (tid, rec) in enumerate(EXECUTIVE_PAGE_TEMPLATES.items(), 1):
            pages.append({
                "id": f"p{idx}",
                "kind": "layout",
                "intent": "analysis" if idx != 6 else "process",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "job": f"verify {tid}",
                "notes": f"notes {tid}",
                "blocks": [
                    {"id": f"h{idx}", "block": "slide_header", "kicker": f"0{idx}", "title": rec["variant"], "takeaway": "computed layout check"},
                    dict(rec["example"]),
                ],
            })
        author = {
            "schema_version": "0.1", "project_id": "v037-batch2-e2e", "revision": 1,
            "brief": {"audience": "Batch 2 验收", "palette_id": "classic"},
            "sources": [], "facts": {}, "pages": pages,
        }
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            ap = t / "a.json"
            bdir = t / "build"
            pptx = t / "batch2.pptx"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(HTR_SCRIPTS / "report_engine.py"), "build", "--geometry-policy", "computed",
                 "--input", str(ap), "--output", str(bdir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            with zipfile.ZipFile(pptx) as zf:
                for i in range(1, 7):
                    root = ET.fromstring(zf.read(f"ppt/slides/slide{i}.xml"))
                    self.assertEqual(len(root.findall(f".//{P_NS}pic")), 0, f"slide{i} must have zero raster fallback")
                # Slide 3 (table/annotated-focus) must contain a real native PowerPoint <a:tbl>
                s3 = ET.fromstring(zf.read("ppt/slides/slide3.xml"))
                self.assertGreaterEqual(len(s3.findall(f".//{A_NS}tbl")), 1)


if __name__ == "__main__":
    unittest.main()
