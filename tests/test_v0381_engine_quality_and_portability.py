from __future__ import annotations

import errno
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "skill-src" / "shared" / "scripts"
ENGINE_SCRIPTS = ROOT / "skill-src" / "how-to-report" / "runtime" / "ppt-engine" / "scripts"
for _p in (HTR_SCRIPTS, SHARED_SCRIPTS, ENGINE_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


class V0381EngineQualityAndPortabilityTests(unittest.TestCase):
    """Component-level regression suite locking all 8 visual & cross-env fixes from 2026-12-12 audit."""

    def test_mind_map_wraps_cleanly_without_silent_ellipsis_and_rejects_overflow(self):
        from presentation_ui_topologies_ext import mind_map_svg
        from report_ppt import TemplateInputError

        spec = {
            "center": {"title": "三问三看", "subtitle": "提出真问题·看透真根因", "icon": "search"},
            "branches": [
                {
                    "label": "一问·用户满意",
                    "side": "left",
                    "tone": "focus",
                    "icon": "comment",
                    "items": [
                        "最近哪件事让你觉得“用户并没有真正满意”？",
                        "追问：只能改一个环节，你建议改什么？",
                    ],
                },
                {
                    "label": "二问·流程堵点",
                    "side": "left",
                    "icon": "sync",
                    "items": [
                        "哪个流程最影响用户满意或效率？",
                        "追问：哪里等待、返工、重复确认最多？",
                    ],
                },
                {
                    "label": "三问·对标差距",
                    "side": "left",
                    "icon": "target",
                    "items": [
                        "与标杆车企标杆岗位差距在哪里？",
                        "追问：对标后最该先改什么、怎么追赶？",
                    ],
                },
                {"label": "看场景", "side": "right", "icon": "compass", "items": ["哪件事、哪个环节、什么频次、影响谁"]},
                {"label": "看根因", "side": "right", "icon": "layers", "items": ["流程/制度/权限/协同/考核/信息/资源/作风"]},
                {"label": "看层级", "side": "right", "icon": "filter", "items": ["支部能改/党委协调/公司破题/跨部门攻坚"]},
            ],
        }
        svg, w, h = mind_map_svg(spec)
        self.assertGreater(w, 1000)
        self.assertGreater(h, 200)
        # Zero silent ellipsis truncation allowed!
        self.assertNotIn("…", svg)
        self.assertNotIn("...", svg)
        self.assertIn("真正满意", svg)
        self.assertIn("跨部门攻坚", svg)

        # Extreme text overflow MUST raise TemplateInputError rather than silently truncating
        bad = {
            "center": {"title": "中心"},
            "branches": [
                {"label": "左1", "side": "left", "items": ["这是一条刻意超过两行容纳极限的超长测试文案用来验证思维导图叶子框绝不再静默截断为省略号而是立即在量测阶段显式报错拦截"]},
                {"label": "右1", "side": "right", "items": ["短项"]},
                {"label": "右2", "side": "right", "items": ["短项"]},
            ],
        }
        with self.assertRaises(TemplateInputError):
            mind_map_svg(bad)

    def test_process_flow_lifts_wide_edge_labels_above_boxes_with_zero_overlap(self):
        from presentation_ui_topologies import process_flow_svg

        colors = {
            "ink": "#333F48", "dark": "#333F48", "accent": "#0077C8", "risk": "#CB333B",
            "muted": "#5A6772", "soft": "#7A8691", "border": "#CBD3DA", "surface": "#F4F6F8",
            "white": "#FFFFFF", "accent_soft": "#EBF4FA", "risk_soft": "#FCEEEE", "rule": "#CBD3DA",
        }
        spec = {
            "nodes": [
                {"id": "ph1", "kind": "start", "label": "动员征集 11/16—30", "note": "党员查找问题（人均≥1条）"},
                {"id": "ph2", "kind": "step", "label": "对标找差 12/1—31", "tone": "focus", "note": "对标学习讨论＋KPI优化"},
                {"id": "ph3", "kind": "step", "label": "支部汇总 1/1—27", "note": "组织生活会＋清单≤5"},
                {"id": "ph4", "kind": "end", "label": "党委汇总 1/28—2月底", "note": "党委清单≤3＋报告"},
            ],
            "edges": [
                {"from": "ph1", "to": "ph2", "label": "党员问题收集表"},
                {"from": "ph2", "to": "ph3", "label": "对标差距清单"},
                {"from": "ph3", "to": "ph4", "label": "支部重点清单＋分析卡"},
            ],
        }
        svg, _w, _h = process_flow_svg(spec, colors)
        root = ET.fromstring(svg)
        node_rects = []
        edge_ticks = []
        pill_rects = []
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            eid = el.get("id") or ""
            if tag == "rect" and "-st" in eid:
                node_rects.append((float(el.get("y")), float(el.get("y")) + float(el.get("height"))))
            elif tag == "line" and "-ed_tick" in eid:
                edge_ticks.append((float(el.get("y1")), float(el.get("y2"))))
            elif tag == "rect" and "-bg" in eid:
                pill_rects.append((float(el.get("y")), float(el.get("y")) + float(el.get("height"))))
        self.assertEqual(len(node_rects), 4)
        self.assertEqual(len(edge_ticks), 3, "All 3 wide edge labels should be lifted cleanly above boxes")
        min_node_top = min(r[0] for r in node_rects)
        for py0, py1 in pill_rects:
            self.assertLessEqual(py1, min_node_top + 0.5, f"Lifted edge pill bottom {py1} overlapped node top {min_node_top}")

    def test_gantt_today_line_skips_header_text_band(self):
        from presentation_ui_topologies import gantt_roadmap_svg

        colors = {
            "ink": "#333F48", "dark": "#333F48", "accent": "#0077C8", "risk": "#CB333B",
            "muted": "#5A6772", "soft": "#7A8691", "border": "#CBD3DA", "surface": "#F4F6F8",
            "white": "#FFFFFF", "accent_soft": "#EBF4FA", "risk_soft": "#FCEEEE", "rule": "#CBD3DA",
        }
        spec = {
            "start": "2026-11-16",
            "end": "2027-02-28",
            "status_date": "2026-12-11",
            "tasks": [
                {"id": "t1", "group": "第一阶段", "name": "动员部署", "start": "2026-11-16", "end": "2026-11-30", "owner": "支部"},
                {"id": "t2", "group": "第二阶段", "name": "对标找差", "start": "2026-12-01", "end": "2026-12-31", "owner": "支部", "tone": "focus"},
            ],
        }
        svg, _w, _h = gantt_roadmap_svg(spec, colors)
        root = ET.fromstring(svg)
        today_line = None
        today_tick = None
        header_bottoms = []
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            eid = el.get("id") or ""
            if tag == "line" and "-today_tick" in eid:
                today_tick = (float(el.get("y1")), float(el.get("y2")))
            elif tag == "line" and "-today" in eid:
                today_line = (float(el.get("y1")), float(el.get("y2")))
            elif tag == "rect" and "-hb" in eid:
                header_bottoms.append(float(el.get("y")) + float(el.get("height")))
        self.assertIsNotNone(today_line)
        self.assertIsNotNone(today_tick)
        # Main dashed line must begin AFTER the dark header band (never slicing '2026 Q4')
        self.assertGreaterEqual(today_line[0], 80.0)
        self.assertLessEqual(today_tick[1], 36.0)

    def test_cover_split_aliases_and_inverted_hierarchy_guardrail(self):
        from presentation_copy_budget import copy_budget
        from presentation_ui_blocks import lower_ui_block
        from presentation_library import profile_identity
        import report_engine

        # 1. Intuitive hero_title + eyebrow aliases compile cleanly into subtitle (36pt) + title (18pt)
        lowered = lower_ui_block({
            "id": "cov",
            "block": "template_design",
            "design": "design.cover/split",
            "content": {
                "eyebrow": "党支部年度工作汇报",
                "hero_title": "2026年党建主题工作汇报",
                "topic": "年度回顾与“破晓 再出发”部署",
                "author": "徐健扬",
                "department": "SVW CIA",
                "date": "2026年12月11日",
            },
        })
        self.assertEqual(lowered["id"], "cov")
        dumped = json.dumps(lowered, ensure_ascii=False)
        self.assertIn("2026年党建主题工作汇报", dumped)

        # 2. Inverted design.cover/split is detected by copy_budget AND blocked by build --for-audience
        inverted_doc = {
            "schema_version": "0.1",
            "project_id": "cover-inv-test",
            "revision": 1,
            "brief": {"audience": "新任书记", "palette_id": "classic", "design_profile": profile_identity()},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "cover",
                    "kind": "layout",
                    "intent": "cover",
                    "page_role": "cover",
                    "blocks": [{
                        "id": "c1",
                        "block": "template_design",
                        "design": "design.cover/split",
                        "content": {
                            "title": "2026年党建主题工作汇报",
                            "topic": "年度回顾 · 解读",
                            "subtitle": "重点：破晓再出发基础知识 · 关键时间节点 · 相关工作安排",
                            "date": "2026年12月11日",
                        },
                    }],
                }
            ],
        }
        cb = copy_budget(inverted_doc)
        self.assertIn("cover", cb["cover_inverted_pages"])
        with tempfile.TemporaryDirectory(prefix="htr-inv-cover-") as tmp:
            t = Path(tmp)
            auth = t / "author.json"
            auth.write_text(json.dumps(inverted_doc, ensure_ascii=False), encoding="utf-8")
            rc = report_engine.main([
                "build", "--for-audience", "--input", str(auth), "--output", str(t / "built"),
            ])
            self.assertNotEqual(rc, 0, "Inverted design.cover/split should be blocked under --for-audience")

    def test_canvas_svg_cjk_font_injection_and_spot_card_embedded_text_warning(self):
        from presentation_canvas_svg import inspect_canvas_svg
        from presentation_copy_budget import copy_budget

        raw_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 140"><rect width="240" height="140" fill="#333F48"/><text x="120" y="70" fill="white" font-size="14">中文测试</text></svg>'
        info = inspect_canvas_svg({"type": "canvas_svg", "svg": raw_svg, "role": "diagram"})
        decoded = info["raw"].decode("utf-8")
        self.assertIn("Noto Sans CJK SC", decoded)
        self.assertIn("Microsoft YaHei", decoded)

        doc = {
            "pages": [{
                "id": "p-spot",
                "intent": "analysis",
                "blocks": [
                    {"id": "h", "block": "slide_header", "title": "测试"},
                    {"id": "scg", "block": "spot_card_grid", "cards": [
                        {"title": "卡一", "detail": "说明一", "svg": raw_svg},
                        {"title": "卡二", "detail": "说明二", "svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 140"><circle cx="120" cy="70" r="30" fill="#0077C8"/></svg>'},
                    ]},
                ],
            }]
        }
        cb = copy_budget(doc)
        cats = [f["category"] for f in cb["pages"][0]["visual_flags"]]
        self.assertIn("spot_svg_embedded_text", cats)

    def test_media_promotes_opaque_rgb_png_from_cairosvg_to_rgba(self):
        from PIL import Image
        from svg_to_pptx.pptx_package import media

        # Build a genuine opaque RGB PNG (mimicking CairoSVG 2.9.1 stripping alpha on opaque SVGs)
        rgb_img = Image.new("RGB", (64, 48), (51, 63, 72))
        buf = io.BytesIO()
        rgb_img.save(buf, format="PNG")
        rgb_bytes = buf.getvalue()

        fake_cairo = mock.Mock()
        fake_cairo.svg2png.return_value = rgb_bytes
        with mock.patch.object(media, "PNG_RENDERER", "cairosvg"), mock.patch.object(media, "cairosvg", fake_cairo, create=True):
            out_png, meta = media.render_svg_bytes(b"<svg/>", 64, 48)
        with Image.open(io.BytesIO(out_png)) as im:
            self.assertEqual(im.format, "PNG")
            self.assertEqual(im.size, (64, 48))
            self.assertEqual(im.mode, "RGBA")
        self.assertEqual(meta["renderer"], "cairosvg")

    def test_publish_candidate_falls_back_cleanly_on_posix_enosys(self):
        import ppt_runtime

        with tempfile.TemporaryDirectory(prefix="htr-pub-") as tmp:
            t = Path(tmp)
            cand = t / "cand.pptx"
            dst = t / "out.pptx"
            cand.write_bytes(b"PK\x03\x04dummy-pptx-bytes")

            def _enosys(_src, _dst):
                raise OSError(errno.ENOSYS, "Function not implemented")

            with mock.patch.object(ppt_runtime.os, "name", "posix"), mock.patch.object(ppt_runtime.os, "link", side_effect=_enosys):
                ppt_runtime._publish_candidate(cand, dst)
                self.assertEqual(dst.read_bytes(), b"PK\x03\x04dummy-pptx-bytes")
                # Must still enforce no-clobber if output already exists!
                with self.assertRaises(FileExistsError):
                    ppt_runtime._publish_candidate(cand, dst)

    def test_storyline_bridge_all_valid_roles_compile_and_pass_measure(self):
        from presentation_content_diagnostics import INTENTS, validate_page_intent
        from presentation_preflight import preflight_document
        from presentation_storyline_bridge import ROLE_INTENT_MAP, VALID_ROLES, compile_storyline_to_author

        for role in VALID_ROLES:
            self.assertIn(ROLE_INTENT_MAP[role], INTENTS, f"ROLE_INTENT_MAP[{role!r}]={ROLE_INTENT_MAP[role]!r} not in INTENTS")

        storyline = {
            "storyline_version": "0.1",
            "project_id": "all-roles-smoke",
            "audience": "管理层",
            "decision_goal": "验证全部角色编译无枚举冲突",
            "pages": [
                {"id": "cover", "role": "cover", "kicker": "专项汇报", "title": "测试汇报", "topic": "全角色检查", "date": "2026-12-12"},
                {"id": "p1", "role": "summary", "title": "总盘概览", "claim": "当前 85% 任务受控，仅 1 项需重点推进", "evidence_summary": "已完成 4 项、滞后 1 项"},
                {"id": "p2", "role": "evidence", "title": "事实核查", "claim": "三项硬指标全部来源于原始通知并已核实", "evidence_summary": "人均至少1条、7工作日反馈、清单不超5项"},
                {"id": "p3", "role": "decision", "title": "决策事项", "claim": "建议立即采纳方案 A，否则延误月底收口", "evidence_summary": "由支委会今日拍板"},
                {"id": "b1", "role": "appendix", "section": "backup", "title": "原始明细", "claim": "完整字段下沉备查供问答追溯", "evidence_summary": "全部原始条目见明细表"},
            ],
        }
        author, _rep = compile_storyline_to_author(storyline)
        for p in author["pages"]:
            validate_page_intent(p)
        pre = preflight_document(author)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])

    def test_dump_text_and_audit_scaffold_end_to_end(self):
        from audit_checklist import AuditValidationError, build_audit_scaffold, extract_rendered_slide_texts, verify_audit_results
        from presentation_library import profile_identity
        import report_engine

        doc = {
            "schema_version": "0.1",
            "project_id": "scaffold-e2e",
            "revision": 1,
            "brief": {"audience": "决策层", "palette_id": "classic", "design_profile": profile_identity()},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1",
                    "kind": "layout",
                    "intent": "summary",
                    "job": "总览状态",
                    "notes": "总盘受控，聚焦唯一风险。",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "总览", "title": "当前进度与唯一卡点", "takeaway": "4 项中 3 项受控，仅 1 项滞后需本日收口"},
                        {"id": "st1", "block": "status_track", "items": [
                            {"label": "动员部署", "status": "done", "note": "已完成"},
                            {"label": "问题征集", "status": "done", "note": "人均1条"},
                            {"label": "对标找差", "status": "active", "note": "进行中"},
                            {"label": "清单汇总", "status": "risk", "note": "滞后风险"},
                        ]},
                        {"id": "f1", "block": "source_footer", "text": "来源：专题通知（2026-11-13）"},
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-scaf-") as tmp:
            t = Path(tmp)
            auth = t / "author.json"
            built = t / "built"
            pptx = t / "out.pptx"
            scaf_path = t / "audit-results.json"
            dump_path = t / "rendered-text.json"
            auth.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

            rc = report_engine.main([
                "build", "--for-audience", "--input", str(auth), "--output", str(built), "--pptx", str(pptx),
            ])
            self.assertEqual(rc, 0)

            rc_dump = report_engine.main(["dump-text", "--build-dir", str(built), "--output", str(dump_path)])
            self.assertEqual(rc_dump, 0)
            dumped = json.loads(dump_path.read_text(encoding="utf-8"))
            self.assertEqual(dumped["page_count"], 1)
            joined = "\n".join(dumped["pages"][0]["lines"])
            self.assertIn("当前进度与唯一卡点", joined)
            self.assertIn("动员部署", joined)

            rc_scaf = report_engine.main([
                "audit-scaffold", "--build-dir", str(built), "--pptx", str(pptx), "--output", str(scaf_path),
            ])
            self.assertEqual(rc_scaf, 0)
            scaf = json.loads(scaf_path.read_text(encoding="utf-8"))
            self.assertEqual(scaf["pages_covered"], ["p1"])
            self.assertEqual(scaf["objectives"]["A1_goal"]["status"], "TODO_REVIEW")
            self.assertIsNone(scaf["objectives"]["A8_cognitive_translation"]["page_checks"][0]["critical_distortion"])

            # Unedited scaffold MUST fail verify (guarantees zero rubber-stamping!)
            with self.assertRaises(AuditValidationError):
                verify_audit_results(built / "validation" / "audit-checklist.json", scaf_path, build_dir=built, pptx_path=pptx)

            # Half-filled scaffold with leftover TODO notes MUST STILL fail verify
            scaf["auditor"]["blind_first_read"] = True
            scaf["auditor"]["method"] = "independent clean subagent blind read and PNG review"
            scaf["auditor"]["viewed_png_pages"] = ["p1"]
            for oid in ("A1_goal", "A2_audience", "A3_narrative_voice", "A4_argument_facts", "A5_visual_craft"):
                scaf["objectives"][oid]["status"] = "pass"
                scaf["objectives"][oid]["note"] = "verified"
            scaf["objectives"]["A8_cognitive_translation"]["status"] = "pass"
            scaf["objectives"]["A8_cognitive_translation"]["page_checks"][0].update({
                "preserved": ["4 项中 3 项受控，仅 1 项滞后"],
                "simplified": ["状态轨道分组呈现"],
                "omitted": [],
                "critical_distortion": False,
            })
            scaf["gate_status"] = "pass"
            scaf_path.write_text(json.dumps(scaf, ensure_ascii=False, indent=2), encoding="utf-8")
            with self.assertRaisesRegex(AuditValidationError, "placeholder"):
                verify_audit_results(built / "validation" / "audit-checklist.json", scaf_path, build_dir=built, pptx_path=pptx)

            # Once ALL placeholders are genuinely replaced, verify passes cleanly
            scaf["objectives"]["A3_narrative_voice"]["headline_reviews"] = [{
                "page_id": "p1",
                "summarization_assessment": "主副标题准确概括四项节点中三项受控、一项滞后的核心结论",
                "declarative_assessment": "完整自然中文陈述句，面向听众清晰直白",
                "verdict": "pass",
                "suggested_rewrite": None,
            }]
            scaf["objectives"]["A5_visual_craft"]["carrier_challenges"] = [{
                "page_id": "p1",
                "cognitive_role": "阶段进展状态跟踪(diagram)",
                "competing_alternatives": [{"modality": "table", "candidate": "ui.evidence_table", "comparison": "表格弱化了状态跃迁与红点卡点直觉"}],
                "enrichment_check": "节点状态图标清晰无多余装饰",
                "verdict": "keep",
                "rationale": "status_track 直观呈现四项进度与唯一风险节点",
            }]
            scaf["objectives"]["A8_cognitive_translation"]["note"] = "verified single status_track page"
            scaf["notes"] = "independent review complete"
            scaf_path.write_text(json.dumps(scaf, ensure_ascii=False, indent=2), encoding="utf-8")
            ver = verify_audit_results(built / "validation" / "audit-checklist.json", scaf_path, build_dir=built, pptx_path=pptx)
            self.assertTrue(ver["valid"])
            self.assertEqual(ver["gate_status"], "pass")


if __name__ == "__main__":
    unittest.main()
