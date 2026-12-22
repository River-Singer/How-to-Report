"""Batch 3 + Tier-3 Acceptance Spec + Experience/Asset Rationale regressions (v0.41.0)."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_checklist as audit_mod  # noqa: E402
import ppt_runtime  # noqa: E402
import presentation_chart_assets as pca  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_doctor import run_doctor  # noqa: E402
from presentation_document import apply_patch_to_document  # noqa: E402
from presentation_experience import (  # noqa: E402
    compact_rationale_summary,
    get_asset_rationale,
    search_asset_rationales,
    search_experience_cases,
    validate_experience_store,
)
from presentation_library import profile_identity  # noqa: E402
from presentation_preflight import preflight_document  # noqa: E402
from presentation_ui_diagrams import wrap as diagram_wrap  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402
import report_engine  # noqa: E402
from report_ppt import TemplateInputError, load_template  # noqa: E402
import run_store  # noqa: E402
import write_boundary  # noqa: E402

_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"


def _run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(SCRIPTS / "report_engine.py"), *args],
        cwd=str(cwd or PROJECT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


class Batch3OoxmlChartsCacheAuditExperienceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokens = load_template()[2]

    def test_01_ooxml_native_wrap_slidenum_language_and_msyh_metrics(self):
        # Verify calibrated Microsoft YaHei advances exist in ppt-engine
        ppt_runtime._engine_modules(include_export=False)
        from svg_to_pptx.drawingml.utils import get_font_advances
        reg = get_font_advances("Microsoft YaHei", "400")
        bold = get_font_advances("Microsoft YaHei", "700")
        self.assertIsNotNone(reg)
        self.assertIsNotNone(bold)
        self.assertGreater(reg["M"], 0.90)
        self.assertIn("ü", reg)
        self.assertIn("ß", bold)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            doc = {
                "schema_version": "0.1",
                "project_id": "en-ooxml-test",
                "revision": 1,
                "brief": {
                    "audience": "Executive Committee",
                    "language": "en-US",
                    "show_slide_numbers": True,
                    "palette_id": "classic",
                    "design_profile": profile_identity(),
                },
                "sources": [],
                "facts": {},
                "pages": [
                    {
                        "id": "p1-cover", "kind": "layout", "intent": "cover",
                        "blocks": [{"id": "h0", "block": "slide_header", "title": "Q4 Readiness", "subtitle": "Summary"}],
                    },
                    {
                        "id": "p2-content", "kind": "layout", "intent": "summary",
                        "blocks": [
                            {"id": "h1", "block": "slide_header", "title": "Platform migration completed on schedule",
                             "takeaway": "Three core services reached 99.95% uptime across Europe and North America."},
                            {"id": "cg1", "block": "card_grid", "items": [
                                {"title": "Reliability", "detail": "Zero severity-1 incidents in Q4."},
                                {"title": "Latency", "detail": "P99 reduced from 420ms to 180ms."},
                            ]},
                            {"id": "ft1", "block": "source_footer", "text": "Source: Platform SRE Q4 Telemetry."},
                        ],
                    },
                ],
            }
            built = root / "built"
            pptx = root / "deck.pptx"
            build_project(doc, built, geometry_policy="computed")
            ppt_runtime.check_project(built, built / "tokens.json")
            ppt_runtime.export_project(built, pptx, built / "tokens.json")

            with ZipFile(pptx) as zf:
                s2 = ET.fromstring(zf.read("ppt/slides/slide2.xml"))
            # HTR text boxes must use wrap="square" for native PowerPoint editability
            wraps = [bp.get("wrap") for bp in s2.findall(f".//{{{_A_NS}}}bodyPr") if bp.get("wrap")]
            self.assertIn("square", wraps)
            # Native <a:fld type="slidenum"> must be emitted on content slide 2
            flds = [el.get("type") for el in s2.findall(f".//{{{_A_NS}}}fld")]
            self.assertIn("slidenum", flds)
            # Language tags must be en-US (not hardcoded zh-CN)
            langs = {r.get("lang") for r in s2.findall(f".//{{{_A_NS}}}rPr") if r.get("lang")}
            self.assertTrue(any(l.lower().startswith("en") for l in langs), langs)

    def test_02_kinsoku_and_german_umlaut_word_wrapping(self):
        # German words with umlauts / ß must never split mid-word
        lines = diagram_wrap("Überprüfung Maßnahme Änderung", 16, 175, 3, "test.de")
        joined = " ".join(lines)
        self.assertIn("Überprüfung", lines[0] if "Überprüfung" in lines[0] else joined)
        for word in ("Überprüfung", "Maßnahme", "Änderung"):
            self.assertTrue(any(word in ln for ln in lines), f"{word} split across lines: {lines}")

        # Opening punctuation must not sit stranded at line end; closing punctuation must not start a line
        zh_lines = diagram_wrap("重点推进（破晓再出发）落地”机制", 16, 115, 3, "test.zh")
        for ln in zh_lines[:-1]:
            self.assertNotIn(ln[-1], "（“「『《【([", zh_lines)
        for ln in zh_lines[1:]:
            self.assertNotIn(ln[0], "，。、；：！？）》」』%”’】)", zh_lines)

    def test_03_charts_negative_labels_pie_sum_guard_and_line_axis_min(self):
        from presentation_document import resolve_text, resolve_value
        from presentation_svg import SceneRenderer

        def _render_chart(asset: str, data: dict, options: dict | None = None) -> ET.Element:
            item = {
                "id": "ch1", "type": "chart", "asset": asset, "frame": [40, 40, 680, 380],
                "data": data, "options": options or {},
            }
            renderer = SceneRenderer({"id": "p1", "kind": "scene", "elements": [item]}, self.tokens, None, resolve_text, resolve_value, {})
            return pca.render_chart_asset(renderer, item)

        # 1) Negative column value label placed below bar tip (y > positive label y), never colliding with bar body
        root = _render_chart(
            "chart.column",
            {"categories": ["A", "B"], "series": [{"name": "偏差", "values": [20, -15]}]},
            options={"show_values": True},
        )
        neg_lbl = next(t for t in root.iter() if t.tag.endswith("text") and (t.text or "").strip() == "-15")
        pos_lbl = next(t for t in root.iter() if t.tag.endswith("text") and (t.text or "").strip() == "20")
        cat_b = next(t for t in root.iter() if t.tag.endswith("text") and (t.text or "").strip() == "B")
        self.assertGreater(float(neg_lbl.get("y")), float(pos_lbl.get("y")))
        self.assertLess(float(neg_lbl.get("y")), float(cat_b.get("y")))

        # 2) Pie declared in % with sum != 100% must raise TemplateInputError
        with self.assertRaisesRegex(TemplateInputError, "100%"):
            _render_chart(
                "chart.pie",
                {"categories": ["A", "B"], "series": [{"name": "占比", "values": [40, 35]}], "unit": "%"},
            )

        # 3) Line chart axis_min is honored even when > 0
        root_ln = _render_chart(
            "chart.line",
            {"categories": ["Q1", "Q2", "Q3"], "series": [{"name": "达成率", "values": [82, 86, 91]}]},
            options={"axis_min": 70, "axis_max": 100},
        )
        tick_texts = {(t.text or "").strip() for t in root_ln.iter() if t.tag.endswith("text")}
        self.assertIn("70", tick_texts)
        self.assertNotIn("0", tick_texts)

    def test_04_onedrive_cloud_reparse_allowed_while_symlinks_and_junctions_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            folder = root / "onedrive-folder"
            folder.mkdir()
            orig_lstat = Path.lstat

            # OneDrive cloud placeholder tag (0x9000001A, non-surrogate): MUST BE ALLOWED
            def cloud_lstat(path, *args, **kwargs):
                if path == folder:
                    return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400, st_reparse_tag=0x9000001A)
                return orig_lstat(path, *args, **kwargs)

            with patch.object(Path, "lstat", cloud_lstat):
                self.assertEqual(run_store.no_links(folder / "file.json"), folder / "file.json")
                self.assertEqual(write_boundary.require_external_write(folder / "out.json"), folder / "out.json")

            # NTFS Junction (0xA0000003, surrogate bit set): MUST BE REJECTED
            def junction_lstat(path, *args, **kwargs):
                if path == folder:
                    return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400, st_reparse_tag=0xA0000003)
                return orig_lstat(path, *args, **kwargs)

            with patch.object(Path, "lstat", junction_lstat):
                with self.assertRaisesRegex(ValueError, "link/reparse"):
                    run_store.no_links(folder / "file.json")
                with self.assertRaisesRegex(ValueError, "link/reparse"):
                    write_boundary.require_external_write(folder / "out.json")

    def test_05_preflight_cache_invalidation_and_cross_page_validation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            svg_file = root / "diag.svg"
            svg_file.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect x="10" y="10" width="180" height="80" fill="#333F48"/></svg>',
                encoding="utf-8",
            )
            doc = {
                "schema_version": "0.1", "project_id": "cache-test", "revision": 1,
                "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": profile_identity()},
                "sources": [], "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "缓存测试"},
                        {"id": "c1", "block": "custom_svg", "svg_path": "diag.svg"},
                    ],
                }],
            }
            cache = root / "cache"
            r1 = preflight_document(doc, asset_root=root, collect_all_errors=True, cache_dir=cache)
            self.assertTrue(r1["valid"])
            self.assertFalse(r1["pages"][0].get("cache_hit", False))

            r2 = preflight_document(doc, asset_root=root, collect_all_errors=True, cache_dir=cache)
            self.assertTrue(r2["valid"])
            self.assertTrue(r2["pages"][0].get("cache_hit", False))

            # Modifying external SVG file must bust cache (cache_hit=False)
            svg_file.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect x="10" y="10" width="180" height="80" fill="#0077C8"/></svg>',
                encoding="utf-8",
            )
            r3 = preflight_document(doc, asset_root=root, collect_all_errors=True, cache_dir=cache)
            self.assertTrue(r3["valid"])
            self.assertFalse(r3["pages"][0].get("cache_hit", False))

            # Modifying brief must bust cache too
            doc2 = copy.deepcopy(doc)
            doc2["brief"]["audience"] = "党委会"
            r4 = preflight_document(doc2, asset_root=root, collect_all_errors=True, cache_dir=cache)
            self.assertTrue(r4["valid"])
            self.assertFalse(r4["pages"][0].get("cache_hit", False))

    def test_06_stale_lock_recovery_and_bounded_patch_snapshots_and_unlock_cli(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ctrl = root / "control.json"
            ctrl.write_bytes(report_engine.encoded({"revision": 1}))
            expected = report_engine.hashlib.sha256(ctrl.read_bytes()).hexdigest()
            lock = ctrl.with_name("control.json.lock")
            # Dead/expired htr-control lock is safely reclaimed
            lock.write_bytes(report_engine.encoded({"owner": "htr-control", "pid": 99999999, "ts": 1.0}))
            updated = report_engine.mutate_control(ctrl, expected, lambda s: {"revision": 2})
            self.assertEqual(updated["revision"], 2)
            self.assertFalse(lock.exists())

            # Bounded patch history snapshots (<= 8 full snapshots after 10 patches)
            doc = {
                "schema_version": "0.1", "project_id": "patch-bound", "revision": 1,
                "brief": {"audience": "exec", "topic": "v0"},
                "locks": [{"path": "/brief/audience", "value": "exec"}],
                "sources": [], "facts": {},
                "pages": [{"id": "p1", "kind": "layout", "blocks": [{"id": "h1", "block": "slide_header", "title": "T"}]}],
            }
            cur = doc
            for i in range(1, 11):
                cur = apply_patch_to_document(
                    cur,
                    [{"op": "replace", "path": "/brief/topic", "value": f"v{i}"}],
                    i,
                    f"op-{i}",
                )
            with_snap = [e for e in cur["_patch_history"] if "result_snapshot" in e]
            without_snap = [e for e in cur["_patch_history"] if "result_snapshot" not in e]
            self.assertEqual(len(with_snap), 8)
            self.assertEqual(len(without_snap), 2)
            self.assertTrue(all("result_sha256" in e for e in without_snap))

            # CLI --unlock-path allows explicit unlock of a locked pointer
            in_p = root / "author.json"
            patch_p = root / "patch.json"
            out_p = root / "author-v2.json"
            in_p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            patch_p.write_text(json.dumps([
                {"op": "replace", "path": "/brief/audience", "value": "board"},
                {"op": "replace", "path": "/locks/0/value", "value": "board"},
            ]), encoding="utf-8")
            res_locked = _run_cli("patch", "--input", str(in_p), "--patch", str(patch_p), "--expected-revision", "1", "--operation-id", "u1", "--output", str(out_p), cwd=root)
            self.assertNotEqual(res_locked.returncode, 0)
            res_unlocked = _run_cli("patch", "--input", str(in_p), "--patch", str(patch_p), "--expected-revision", "1", "--operation-id", "u1", "--unlock-path", "/brief/audience", "--output", str(out_p), cwd=root)
            self.assertEqual(res_unlocked.returncode, 0, res_unlocked.stderr)
            self.assertEqual(json.loads(out_p.read_text(encoding="utf-8"))["brief"]["audience"], "board")

    def test_07_tier3_acceptance_spec_and_audit_zero_false_pass(self):
        doc = {
            "schema_version": "0.1", "project_id": "dangjian-spec", "revision": 1,
            "brief": {
                "audience": "党委书记",
                "palette_id": "classic",
                "design_profile": profile_identity(),
                "acceptance_spec": {
                    "audience_goal": "向书记做破晓再出发活动解读，非项目进度跟踪",
                    "must_cover": [
                        {"topic": "四个文化", "keywords": ["四个文化", "求真文化"]},
                        {"topic": "三问", "keywords": ["三问"]},
                        {"topic": "当前时间节点", "keywords": ["当前节点", "当前阶段"]},
                    ],
                    "must_not_include": ["延期", "交付材料清单"],
                    "section_page_limits": [
                        {"topic": "历年党建", "keywords": ["历年党建", "2021"], "max_pages": 1, "blocking": True},
                    ],
                },
            },
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1-history-a", "kind": "layout",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "历年党建2021-2025脉络 (ref1-ref2)"},
                        {"id": "c1", "block": "callout_banner", "label": "说明", "text": "部分工作出现延期，涉及交付材料清单。"},
                    ],
                },
                {
                    "id": "p2-history-b", "kind": "layout",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "历年党建回顾续页"},
                        {"id": "c2", "block": "card_grid", "items": [
                            {"title": "四个文化", "detail": "求真文化与担当文化"},
                            {"title": "当前阶段", "detail": "处于方案解读期"},
                        ]},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            author_path = root / "author.json"
            author_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

            # 1) Doctor catches forbidden leak, missing coverage ("三问"), section page limit, and (ref1-ref2)
            diag = run_doctor(author_path=author_path, run_preflight=False)
            codes = {f["code"] for f in diag["blockers"] + diag["warnings"]}
            self.assertIn("DOC_ACCEPTANCE_FORBIDDEN_LEAK", codes)
            self.assertIn("DOC_ACCEPTANCE_MISSING_COVERAGE", codes)
            self.assertIn("DOC_ACCEPTANCE_PAGE_BUDGET_EXCEEDED", codes)
            self.assertIn("DOC_INTERNAL_REF_LEAK", codes)
            self.assertEqual(diag["status"], "blocked")

            # 2) copy_budget catches internal_ref_leak in hard_voice_leak_pages
            cb = copy_budget(doc)
            self.assertIn("p1-history-a", cb["hard_voice_leak_pages"])

            # 3) audit verify blocks rubber-stamped pass when acceptance_spec or hard_voice_leak_pages fails
            built = root / "built"
            build_project(doc, built, geometry_policy="computed")
            cl = audit_mod.build_audit_checklist(built, copy_review=cb)
            cl_path = root / "checklist.json"
            cl_path.write_text(json.dumps(cl, ensure_ascii=False, indent=2), encoding="utf-8")
            scaf = audit_mod.build_audit_scaffold(cl_path, build_dir=built)
            self.assertIn("png_sha256", scaf["auditor"])
            # Fill scaffold as fake "pass" -> verify_audit_results MUST refuse overclaim ("blocked")
            fake_pass = copy.deepcopy(scaf)
            fake_pass["auditor"]["method"] = "independent check"
            fake_pass["auditor"]["blind_first_read"] = True
            fake_pass["auditor"]["viewed_png_pages"] = ["p1-history-a", "p2-history-b"]
            fake_pass["notes"] = "reviewed"
            fake_pass["gate_status"] = "pass"
            for oid, obj in fake_pass["objectives"].items():
                obj["status"] = "pass"
                obj["note"] = "checked"
                if "headline_reviews" in obj:
                    for hr in obj["headline_reviews"]:
                        hr.update(
                            summarization_assessment=f"{hr['page_id']} 标题已概括本页主题判断",
                            declarative_assessment=f"{hr['page_id']} 陈述完整清晰",
                            verdict="pass",
                            suggested_rewrite=None,
                        )
                if "carrier_challenges" in obj:
                    for cc in obj["carrier_challenges"]:
                        cc.update(
                            cognitive_role="时间线演进呈现(diagram)",
                            competing_alternatives=[{"modality": "table", "candidate": "ui.evidence_table", "comparison": "表格不如时间轴直观"}],
                            enrichment_check="节点标注齐全",
                            verdict="keep",
                            rationale=f"{cc['page_id']} 载体适配",
                        )
                if "page_checks" in obj:
                    for pc in obj["page_checks"]:
                        pc["preserved"] = ["item"]
                        pc["critical_distortion"] = False
            with self.assertRaisesRegex(audit_mod.AuditValidationError, "overclaims"):
                audit_mod.verify_audit_results(cl_path, fake_pass, build_dir=built)
            fake_pass["gate_status"] = "blocked"
            verified = audit_mod.verify_audit_results(cl_path, fake_pass, build_dir=built)
            self.assertEqual(verified["gate_status"], "blocked")
            fact_cats = {b["category"] for b in verified["objective_fact_blockers"]}
            vis_cats = {b["category"] for b in verified["objective_visual_blockers"]}
            self.assertIn("acceptance_forbidden_term_leak", fact_cats)
            self.assertIn("acceptance_missing_required_topic", fact_cats)
            self.assertIn("hard_voice_or_ref_leak", vis_cats)

            # 4) Contradiction guard: core objective status='pass' with unresolved P0 finding raises AuditValidationError
            p0_contra = copy.deepcopy(fake_pass)
            first_obj_id = next(iter(p0_contra["objectives"]))
            p0_contra["objectives"][first_obj_id]["findings"] = [
                {"severity": "P0", "page_id": "p1-history-a", "summary": "严重失实", "resolved": False}
            ]
            with self.assertRaisesRegex(audit_mod.AuditValidationError, "contradicts status='pass'"):
                audit_mod.verify_audit_results(cl_path, p0_contra, build_dir=built)

    def test_08_experience_and_asset_rationale_lazy_retrieval_and_store_integrity(self):
        # 1) Whole store passes integrity & anti-blind-copy validation
        val = validate_experience_store()
        self.assertTrue(val["valid"], val["errors"])
        self.assertEqual(val["seed_count"], 169)
        self.assertGreaterEqual(val["reviewed_count"], 24)
        self.assertGreaterEqual(val["case_count"], 1)

        # 2) Direct card lookup & compact summary
        card = get_asset_rationale("ui.card_grid")
        self.assertEqual(card["rationale_maturity"], "source_reviewed")
        self.assertEqual(card["historical_origin"]["status"], "not_documented")
        summary = compact_rationale_summary("ui.status_track")
        self.assertIn("misleading_inference", summary)

        # 3) Lazy search returns bounded top-K
        res_r = search_asset_rationales("四个文化 并列概念", limit=3)
        self.assertLessEqual(res_r["returned_count"], 3)
        self.assertTrue(any(c["asset_id"] == "ui.card_grid" for c in res_r["cards"]))

        res_c = search_experience_cases("timeline gantt comparison", limit=2)
        self.assertGreaterEqual(res_c["returned_count"], 1)
        self.assertFalse(res_c["cases"][0]["transfer_policy"]["case_facts_transferable"])
        self.assertTrue(res_c["cases"][0]["transfer_policy"]["must_rederive_asset_choice"])

        # 4) CLI discover --rationale, discover --cases, discover ui.card_grid, and route rationale_summary
        d_rat = _run_cli("discover", "--rationale", "--query", "sankey 流量")
        self.assertEqual(d_rat.returncode, 0, d_rat.stderr)
        rat_payload = json.loads(d_rat.stdout)
        self.assertEqual(rat_payload["cards"][0]["asset_id"], "chart.sankey")

        d_case = _run_cli("discover", "--cases", "--query", "visual asset")
        self.assertEqual(d_case.returncode, 0, d_case.stderr)
        self.assertEqual(json.loads(d_case.stdout)["cases"][0]["case_status"], "illustrative")

        d_one = _run_cli("discover", "ui.card_grid")
        self.assertEqual(d_one.returncode, 0, d_one.stderr)
        self.assertIn("rationale", json.loads(d_one.stdout))

        routed = route_visual("破晓再出发四个文化核心内涵解读，无进度状态")
        self.assertIn("rationale_summary", routed["primary_recommendation"])

    def test_09_svg_namespace_isolation_ideographic_space_and_kinsoku_pushdown(self):
        """Regression guard for 3 subtle runtime bugs caught during full CI verification."""
        from presentation_typography import measure_text_block, resolve_text_style
        from presentation_svg import SceneRenderer, runtime_helpers
        from report_ppt import load_template
        import presentation_ui_diagrams as diagrams

        # 1) SceneRenderer.render() must always emit default SVG namespace even after OOXML content-types pollutes ''
        ET.register_namespace("", "http://schemas.openxmlformats.org/package/2006/content-types")
        _, _, tokens = load_template()
        page = {"id": "ns-check", "elements": [{"id": "t1", "type": "text", "frame": [60, 60, 400, 60], "text": "命名空间隔离"}]}
        svg, _, _ = SceneRenderer(page, tokens, None, lambda v, f: v, lambda v, f: v, {}).render()
        self.assertTrue(svg.startswith("<svg "), f"unexpected SVG prefix after OOXML namespace pollution: {svg[:80]}")
        self.assertNotIn("<ns0:svg", svg)

        # 2) measure_text_block must converge cleanly on full-width ideographic space \u3000 at boundary width
        style = resolve_text_style(tokens, "body", {"font_size": 24, "weight": 700})
        layout = measure_text_block("刚性增量\u30003 套系统今年 Q4 过保转维，对应 +35 万元", 226.740741, style, runtime_helpers())
        self.assertGreaterEqual(len(layout["lines"]), 3)
        self.assertTrue(all(w <= 226.75 for w in layout["widths"]))

        # 3) Double closing punctuation (”？) must terminate monotonically via push-down without overflow or ping-pong
        lines = diagrams.wrap("最近哪件事让你觉得“用户并没有真正满意”？", 13.5, 264, 2, "mind_map.test")
        self.assertEqual(len(lines), 2)
        self.assertFalse(lines[1][0] in diagrams._LEADING_PUNCT)


if __name__ == "__main__":
    unittest.main()
