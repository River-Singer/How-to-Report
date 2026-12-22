"""Phase 3 tests: <=6KB SKILL.md, 5-verb CLI, lightweight 2-file Audit JSON, and shared claim+qualifier binding."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src" / "how-to-report"
SHARED = PROJECT / "skill-src" / "shared"
ENGINE = OWN / "scripts" / "report_engine.py"

sys.path.insert(0, str(SHARED / "scripts"))
sys.path.insert(0, str(OWN / "scripts"))

import audit_checklist as audit_mod
from presentation_compiler import build_project
from presentation_sources import run_identity


def run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(ENGINE), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def make_valid_results(checklist: dict, checklist_path: Path, pptx_path: Path, *, gate_status: str = "pass") -> dict:
    pages = [p["page_id"] for p in checklist["pages"]]
    a8_pages = list(checklist.get("a8_triggered_pages", []))
    objectives = {
        "A1_goal": {"status": "pass", "summary": "直接回答了预算与机制两个核心决策问题", "findings": []},
        "A2_audience": {"status": "pass", "summary": "全程以在场汇报人面向决策班子开口", "findings": []},
        "A3_narrative_voice": {"status": "pass", "summary": "隐性第一人称自然平实，无套话与政治腔", "findings": []},
        "A4_argument_facts": {"status": "pass", "summary": "数字口径与边界条件与原资料一致", "findings": []},
        "A5_visual_craft": {"status": "pass", "summary": "已逐页核看渲染PNG，黑灰白主色克制无溢出", "findings": []},
    }
    if checklist.get("headline_review_pages"):
        objectives["A3_narrative_voice"]["headline_reviews"] = [
            {
                "page_id": pid,
                "summarization_assessment": f"{pid} 标题准确提炼了本页面向决策听众的核心判断",
                "declarative_assessment": f"{pid} 主副标题陈述自然完整，无电报缩略或看板标签腔",
                "verdict": "pass",
                "suggested_rewrite": None,
            }
            for pid in checklist["headline_review_pages"]
        ]
    if checklist.get("visual_carrier_challenge_pages"):
        objectives["A5_visual_craft"]["carrier_challenges"] = [
            {
                "page_id": pid,
                "cognitive_role": f"{pid} 核心机制与论据呈现",
                "competing_alternatives": [{"modality": "table", "candidate": f"alt_tbl_{i}", "comparison": f"{pid} 对比明细表与当前视觉表达直觉性"}],
                "enrichment_check": f"{pid} 核查图标与装饰克制边界",
                "verdict": "keep",
                "rationale": f"{pid} 当前载体更直观呈现核心关系",
            }
            for i, pid in enumerate(checklist["visual_carrier_challenge_pages"])
        ]
    if a8_pages:
        objectives["A8_cognitive_translation"] = {
            "status": "pass",
            "page_checks": [
                {
                    "page_id": pid,
                    "preserved": ["核心输入-处理-输出因果链"],
                    "simplified": ["省略后台重试轮询细节"],
                    "omitted": ["非主路径日志字段"],
                    "critical_distortion": False,
                }
                for pid in a8_pages
            ],
            "findings": [],
        }
    return {
        "schema": audit_mod.RESULTS_SCHEMA,
        "checklist_sha256": hashlib.sha256(checklist_path.read_bytes()).hexdigest(),
        "input_sha256": checklist["input_sha256"],
        "pptx_sha256": hashlib.sha256(pptx_path.read_bytes()).hexdigest(),
        "auditor": {
            "context": "isolated_clean",
            "blind_first_read": True,
            "blind_summary": "首轮盲读即可准确复述核心结论与机制边界",
            "viewed_png_pages": pages,
        },
        "pages_covered": pages,
        "objectives": objectives,
        "additional_checks": [
            {"id": "tone-spot-check", "status": "pass", "summary": "口播顺口无AI腔", "findings": []}
        ],
        "gate_status": gate_status,
    }


class Phase3SlimAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="phase3-slim-audit-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_skill_md_is_structured_and_has_required_links(self):
        skill_path = OWN / "SKILL.md"
        text = skill_path.read_text(encoding="utf-8")
        # User directive (2026-12-22): no artificial 6 KB byte cap on SKILL.md; enforce structured hierarchy & scannability.
        headings = [ln for ln in text.splitlines() if ln.startswith("## ")]
        self.assertGreaterEqual(len(headings), 5, "SKILL.md must organize core rules into >=5 structured sections")
        self.assertLess(max(len(ln) for ln in text.splitlines()), 700, "SKILL.md must avoid dense mega-paragraphs")
        for verb in ("discover", "draft", "measure", "build", "audit"):
            self.assertIn(verb, text)
        for link in (
            "references/ppt-handoff.md",
            "references/graph-model.md",
            "references/workspace-contract.md",
            "references/host-capabilities.md",
            "references/topic-index.md",
            "references/audience-copy.md",
            "assets/design-system/contact-sheets/01-skeleton-blocks.png",
        ):
            self.assertIn(link, text)
        self.assertIn("隐性第一人称", text)
        self.assertIn("黑灰白", text)

        # Ensure ppt-data-display.md uses the 3-question test rather than blanket mandate
        data_display = (SHARED / "references" / "ppt-data-display.md").read_text(encoding="utf-8")
        self.assertIn("阅读任务", data_display)
        self.assertNotIn("数据必画图", data_display)

    def _build_two_page_deck(self):
        author_path = self.root / "author.json"
        res_draft = run_cli("draft", "--init", "--output", str(author_path), "--project-id", "p3-e2e", cwd=self.root)
        self.assertEqual(res_draft.returncode, 0, res_draft.stderr)
        draft_payload = json.loads(res_draft.stdout)
        self.assertEqual(draft_payload["mode"], "scaffold")

        author = json.loads(author_path.read_text(encoding="utf-8"))
        # Add page 2 with native canvas_svg to trigger A8 cognitive translation check
        svg_markup = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 300">'
            '<rect x="20" y="70" width="200" height="120" rx="8" fill="#F2F2F2" stroke="#333F48" stroke-width="2"/>'
            '<text x="120" y="138" font-size="22" text-anchor="middle" fill="#1F2933">原始数据接入</text>'
            '<line x1="220" y1="130" x2="290" y2="130" stroke="#333F48" stroke-width="3"/>'
            '<rect x="290" y="70" width="220" height="120" rx="8" fill="#333F48"/>'
            '<text x="400" y="138" font-size="22" text-anchor="middle" fill="#FFFFFF">规则引擎校验</text>'
            '<line x1="510" y1="130" x2="580" y2="130" stroke="#1E6FD9" stroke-width="3"/>'
            '<rect x="580" y="70" width="200" height="120" rx="8" fill="#FFFFFF" stroke="#1E6FD9" stroke-width="2"/>'
            '<text x="680" y="138" font-size="22" text-anchor="middle" fill="#1F2933">自动签发回执</text>'
            "</svg>"
        )
        author["pages"].append({
            "id": "p2-mechanism",
            "kind": "layout",
            "intent": "architecture",
            "job": "说明规则引擎三段校验链路",
            "layout_version": "0.1",
            "layout": {
                "id": "p2-root",
                "type": "column",
                "padding": 52,
                "gap": 18,
                "children": [
                    {"id": "p2-title", "type": "leaf", "element": {"type": "text", "text": "三段校验将错单拦截在签发前", "role": "title"}},
                    {"id": "p2-diag", "type": "leaf", "element": {"type": "canvas_svg", "svg": svg_markup, "alt": "三段校验链路图"}},
                    {"id": "p2-foot", "type": "leaf", "element": {"type": "text", "text": "来源：系统验收记录（仅覆盖在线主通道）。", "role": "caption"}},
                ],
            },
        })
        author_path.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")

        res_measure = run_cli("measure", "--input", str(author_path), cwd=self.root)
        self.assertEqual(res_measure.returncode, 0, res_measure.stderr)
        measured = json.loads(res_measure.stdout)
        self.assertTrue(measured.get("valid"), measured)

        built_dir = self.root / "built"
        pptx_path = self.root / "report.pptx"
        res_build = run_cli(
            "build", "--for-audience", "--input", str(author_path),
            "--output", str(built_dir), "--geometry-policy", "computed",
            "--pptx", str(pptx_path), "--render-pngs",
            cwd=self.root,
        )
        self.assertEqual(res_build.returncode, 0, res_build.stderr)
        build_out = json.loads(res_build.stdout)
        return author_path, built_dir, pptx_path, build_out

    def test_five_verb_cli_end_to_end_and_audit_pass(self):
        # 1. discover
        res_disc_all = run_cli("discover", cwd=self.root)
        self.assertEqual(res_disc_all.returncode, 0, res_disc_all.stderr)
        disc_all = json.loads(res_disc_all.stdout)
        self.assertGreaterEqual(disc_all["ui_blocks_count"], 71)
        self.assertEqual(len(disc_all["contact_sheets"]), 7)

        res_sheets = run_cli("discover", "--sheets", cwd=self.root)
        self.assertEqual(res_sheets.returncode, 0, res_sheets.stderr)
        self.assertEqual(len(json.loads(res_sheets.stdout)["contact_sheets"]), 7)

        res_one = run_cli("discover", "ui.budget_bridge", cwd=self.root)
        self.assertEqual(res_one.returncode, 0, res_one.stderr)
        self.assertEqual(json.loads(res_one.stdout)["id"], "ui.budget_bridge")

        # 2-4. draft -> measure -> build --render-pngs
        _, built_dir, pptx_path, build_out = self._build_two_page_deck()
        self.assertTrue(pptx_path.is_file())
        checklist_path = Path(build_out["audit_checklist_ref"])
        self.assertTrue(checklist_path.is_file())
        self.assertEqual(build_out["a8_triggered_pages"], ["p2-mechanism"])

        checklist = json.loads(checklist_path.read_text(encoding="utf-8"))
        self.assertEqual(checklist["schema"], audit_mod.CHECKLIST_SCHEMA)
        self.assertEqual(checklist["page_count"], 2)
        if build_out.get("previews", {}).get("status") == "ok":
            self.assertEqual(len(build_out["previews"]["files"]), 2)
            for p_entry in checklist["pages"]:
                self.assertTrue(p_entry["png_preview_ref"] and Path(p_entry["png_preview_ref"]).is_file())

        # 5. audit verify PASS via report_engine.py AND standalone audit_checklist.py
        results = make_valid_results(checklist, checklist_path, pptx_path)
        results_path = self.root / "audit-results.json"
        results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

        res_audit = run_cli(
            "audit", "--build-dir", str(built_dir), "--pptx", str(pptx_path), "--results", str(results_path),
            cwd=self.root,
        )
        self.assertEqual(res_audit.returncode, 0, res_audit.stderr)
        verified = json.loads(res_audit.stdout)
        self.assertTrue(verified["valid"])
        self.assertEqual(verified["gate_status"], "pass")
        self.assertEqual(verified["pages_covered"], 2)
        self.assertEqual(verified["additional_checks_count"], 1)

        # Verify legacy checkpoint still passes even though validation/audit-checklist.json & validation/previews exist
        res_cp = run_cli("checkpoint", "--build-dir", str(built_dir), "--pptx", str(pptx_path), cwd=self.root)
        self.assertEqual(res_cp.returncode, 0, res_cp.stderr)

        # Verify standalone report-audit packaged script works too
        audit_script = PROJECT / "skills" / "report-audit" / "scripts" / "audit_checklist.py"
        if audit_script.is_file():
            res_standalone = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(audit_script), "verify",
                 "--checklist", str(checklist_path), "--results", str(results_path),
                 "--build-dir", str(built_dir), "--pptx", str(pptx_path)],
                cwd=str(self.root), capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(res_standalone.returncode, 0, res_standalone.stderr)

    def test_audit_negative_gates_block_tampering_omission_and_a8_distortion(self):
        _, built_dir, pptx_path, build_out = self._build_two_page_deck()
        checklist_path = Path(build_out["audit_checklist_ref"])
        checklist = json.loads(checklist_path.read_text(encoding="utf-8"))
        base_results = make_valid_results(checklist, checklist_path, pptx_path)

        # (a) Author prefilling pass/status in checklist must be rejected
        bad_cl = deepcopy(checklist)
        bad_cl["objectives"][0]["status"] = "pass"
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "cannot prefill"):
            audit_mod.validate_audit_checklist(bad_cl)

        bad_cl2 = deepcopy(checklist)
        bad_cl2["gate_status"] = "pass"
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "cannot prefill"):
            audit_mod.validate_audit_checklist(bad_cl2)

        # (b) Missing page coverage rejected
        miss_page = deepcopy(base_results)
        miss_page["pages_covered"] = ["p1-overview"]
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "missing page coverage"):
            audit_mod.verify_audit_results(checklist_path, miss_page, build_dir=built_dir, pptx_path=pptx_path)

        # (c) Stale audit after deck or PPTX edit rejected
        tampered_pptx = self.root / "report-edited.pptx"
        tampered_pptx.write_bytes(pptx_path.read_bytes() + b"\x00")
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "stale audit"):
            audit_mod.verify_audit_results(checklist_path, base_results, build_dir=built_dir, pptx_path=tampered_pptx)

        stale_res = deepcopy(base_results)
        stale_res["input_sha256"] = "0" * 64
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "input_sha256"):
            audit_mod.verify_audit_results(checklist_path, stale_res, build_dir=built_dir, pptx_path=pptx_path)

        # (d) Non-isolated auditor or non-blind first read rejected
        non_iso = deepcopy(base_results)
        non_iso["auditor"]["context"] = "same_session"
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "isolated_clean"):
            audit_mod.verify_audit_results(checklist_path, non_iso, build_dir=built_dir, pptx_path=pptx_path)

        non_blind = deepcopy(base_results)
        non_blind["auditor"]["blind_first_read"] = False
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "blind_first_read"):
            audit_mod.verify_audit_results(checklist_path, non_blind, build_dir=built_dir, pptx_path=pptx_path)

        # (e) Unviewed PNG pages forces blocked & rejects overclaim
        no_png = deepcopy(base_results)
        no_png["auditor"]["viewed_png_pages"] = ["p1-overview"]
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "overclaims"):
            audit_mod.verify_audit_results(checklist_path, no_png, build_dir=built_dir, pptx_path=pptx_path)
        no_png["gate_status"] = "blocked"
        out_nopng = audit_mod.verify_audit_results(checklist_path, no_png, build_dir=built_dir, pptx_path=pptx_path)
        self.assertEqual(out_nopng["gate_status"], "blocked")
        self.assertEqual(out_nopng["unviewed_png_pages"], ["p2-mechanism"])

        # (f) A8 critical_distortion=True blocks delivery & CLI returns exit code 2
        a8_bad = deepcopy(base_results)
        a8_bad["objectives"]["A8_cognitive_translation"]["page_checks"][0]["critical_distortion"] = True
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "overclaims"):
            audit_mod.verify_audit_results(checklist_path, a8_bad, build_dir=built_dir, pptx_path=pptx_path)
        a8_bad["gate_status"] = "blocked"
        a8_bad["objectives"]["A8_cognitive_translation"]["status"] = "fail"
        bad_path = self.root / "audit-blocked.json"
        bad_path.write_text(json.dumps(a8_bad, ensure_ascii=False, indent=2), encoding="utf-8")
        res_blocked = run_cli("audit", "--build-dir", str(built_dir), "--pptx", str(pptx_path), "--results", str(bad_path), cwd=self.root)
        self.assertEqual(res_blocked.returncode, 2)
        blocked_out = json.loads(res_blocked.stdout)
        self.assertEqual(blocked_out["gate_status"], "blocked")
        self.assertEqual(len(blocked_out["a8_critical_distortions"]), 1)

        # (g) Unresolved P1 -> conditional (cannot claim pass); resolved P0 -> pass
        p1_res = deepcopy(base_results)
        p1_res["objectives"]["A3_narrative_voice"]["findings"] = [
            {"severity": "P1", "page_id": "p1-overview", "summary": "副标题略长", "resolved": False}
        ]
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "overclaims"):
            audit_mod.verify_audit_results(checklist_path, p1_res, build_dir=built_dir, pptx_path=pptx_path)
        p1_res["gate_status"] = "conditional"
        out_p1 = audit_mod.verify_audit_results(checklist_path, p1_res, build_dir=built_dir, pptx_path=pptx_path)
        self.assertEqual(out_p1["gate_status"], "conditional")

        p0_resolved = deepcopy(base_results)
        p0_resolved["objectives"]["A4_argument_facts"]["findings"] = [
            {"severity": "P0", "page_id": "p1-overview", "summary": "已修复分母口径", "resolved": True}
        ]
        out_p0_ok = audit_mod.verify_audit_results(checklist_path, p0_resolved, build_dir=built_dir, pptx_path=pptx_path)
        self.assertEqual(out_p0_ok["gate_status"], "pass")

    def test_message_contract_allows_same_node_for_claim_and_qualifier(self):
        # Single natural Chinese sentence carries both the claim and its scope qualifier
        (self.root / "material.txt").write_bytes(b"pilot records")
        run = {
            "contract_version": "0.1", "run_id": "run-q", "mode": "analyze-first", "work_status": "in_progress",
            "sources": [{"id": "s1", "revision": 1, "ref": "material.txt"}],
            "artifacts": [], "checks": [], "semantic_ref": "semantic.json",
        }
        semantic = {
            "contract_version": "0.1", "run_id": "run-q",
            "nodes": [
                {"id": "c1", "revision": 1, "kind": "synthesis",
                 "text": "仅在本次试点样本内，单均处理时长下降30%。",
                 "uses": [{"id": "s1", "revision": 1}]},
            ],
        }
        (self.root / "run.json").write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")
        (self.root / "semantic.json").write_text(json.dumps(semantic, ensure_ascii=False), encoding="utf-8")
        refs = [{"id": "c1", "revision": 1}]
        identity, _ = run_identity(self.root / "run.json", refs, "frozen")

        doc = {
            "schema_version": "0.1", "project_id": "same-node-claim-qualifier", "revision": 1,
            "brief": {
                "audience": "评审组",
                "message_architecture": {
                    "version": "0.1", "communication_intent": ["交代试点结果与适用边界"],
                    "audience_outcome": "明确试点边界",
                    "top_level_messages": [{"page_id": "p1", "node_id": "headline"}],
                },
            },
            "sources": [{"id": "adopted", "revision": 1, "binding": {
                "kind": "run", "ref": "run.json", "run_id": "run-q", "refs": refs,
                "selection": "frozen", "sha256": identity["sha256"],
            }}],
            "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "layout_version": "0.1", "job": "用一句自然话同时交代结论与试点边界",
                "layout": {
                    "id": "root", "type": "column", "padding": 60, "gap": 20,
                    "children": [{"id": "headline", "type": "leaf", "element": {"type": "text", "text": "仅在本次试点样本内，单均处理时长下降30%。"}}],
                },
                "design_brief": {
                    "version": "0.1", "audience_move": "认可试点有效且知悉样本边界",
                    "messages": [{
                        "node_id": "headline", "claim_kind": "synthesis", "role": "primary",
                        "wording": "verbatim",
                        "semantic_ref": {"source_ref": {"id": "adopted", "revision": 1}, "target_ref": refs[0]},
                        "evidence_refs": [{"source_ref": {"id": "adopted", "revision": 1}, "target_ref": {"id": "s1", "revision": 1}}],
                    }],
                    "audience_handoff": {
                        "claim_node_id": "headline",
                        "design_relation": "同一自然句完整承载主判断与样本边界限定",
                        "disclosures": [{"role": "qualifier", "node_id": "headline"}],
                    },
                },
            }],
        }
        receipt = build_project(doc, self.root / "built-same-node", source_root=self.root, geometry_policy="computed")
        self.assertEqual(receipt["page_count"], 1)

        # Duplicate (role, node_id) must still be rejected
        dup_doc = deepcopy(doc)
        dup_doc["pages"][0]["design_brief"]["audience_handoff"]["disclosures"].append(
            {"role": "qualifier", "node_id": "headline"}
        )
        with self.assertRaisesRegex(ValueError, "distinct"):
            build_project(dup_doc, self.root / "built-dup", source_root=self.root, geometry_policy="computed")

    def test_legacy_cli_subcommands_remain_compatible(self):
        res_ui = run_cli("ui-blocks", "--sheets", cwd=self.root)
        self.assertEqual(res_ui.returncode, 0, res_ui.stderr)
        res_atoms = run_cli("atoms", cwd=self.root)
        self.assertEqual(res_atoms.returncode, 0, res_atoms.stderr)

    def test_written_argument_register_is_the_default_voice(self):
        skill = (OWN / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("书面议论", skill)
        self.assertIn("论点", skill)
        self.assertIn("下一步安排", skill)
        self.assertIn("copy_budget", skill)
        copy = (SHARED / "references" / "audience-copy.md").read_text(encoding="utf-8")
        self.assertIn("书面议论", copy)
        self.assertNotIn("口语入文", copy)
        self.assertIn("从正确立场把材料写出来", copy)
        audit_skill = (PROJECT / "skill-src" / "report-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("audience-copy.md#从正确立场把材料写出来", audit_skill)
        example = (SHARED / "assets" / "examples" / "report-proposal.md").read_text(encoding="utf-8")
        body = example.split("## 逐页内容", 1)[1].split("## 来源与教学说明", 1)[0]
        for oral in ("请您", "我们", "我先", "拍板", "凑出来", "一块商定"):
            self.assertNotIn(oral, body)

    def test_copy_budget_flags_text_heavy_pages_and_measure_reports_it(self):
        from presentation_copy_budget import copy_budget, LIMIT
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 100">'
               '<text x="10" y="50" font-size="20">现状</text><text x="200" y="50" font-size="20">结果</text></svg>')
        heavy_text = "合并口径未确认导致重复记录进入新库并造成开票与应收账龄统计失真" * 10
        doc = {"pages": [
            {"id": "lean", "kind": "layout", "notes": heavy_text, "blocks": [
                {"id": "h", "block": "slide_header", "kicker": "风险", "title": "口径不定将污染新库", "highlight": "污染新库"},
                {"id": "d", "type": "leaf", "element": {"type": "canvas_svg", "svg": svg, "alt": heavy_text}},
                {"id": "f", "block": "source_footer", "text": heavy_text}]},
            {"id": "heavy", "kind": "layout", "blocks": [
                {"id": "h2", "block": "slide_header", "title": "文字过多的页面"},
                {"id": "c", "block": "callout_banner", "label": "说明", "text": heavy_text}]},
        ]}
        budget = copy_budget(doc)
        lean, heavy = budget["pages"]
        self.assertEqual(lean["svg_chars"], 4)
        self.assertEqual(lean["visible_chars"], len("风险口径不定将污染新库") + 4)
        self.assertEqual(lean["status"], "ok")
        self.assertGreater(heavy["visible_chars"], LIMIT)
        self.assertEqual(budget["over_limit_pages"], ["heavy"])

        author_path = self.root / "author.json"
        res_draft = run_cli("draft", "--init", "--output", str(author_path), cwd=self.root)
        self.assertEqual(res_draft.returncode, 0, res_draft.stderr)
        res_measure = run_cli("measure", "--input", str(author_path), cwd=self.root)
        self.assertEqual(res_measure.returncode, 0, res_measure.stderr)
        measured = json.loads(res_measure.stdout)
        self.assertIn("copy_budget", measured)
        self.assertEqual(measured["copy_budget"]["pages"][0]["page_id"], "p1-overview")
        self.assertEqual(measured["copy_budget"]["over_limit_pages"], [])


if __name__ == "__main__":
    unittest.main()
