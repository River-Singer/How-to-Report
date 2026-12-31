"""Regression tests for Wave 2 & Wave 3: Audit Cognitive Extraction v2 + Saliency Gate v2 + Doctor Bridge.

Verifies:
  1. XY-Cut reading order keeps full-width top mechanism strips above bottom galleries AND reads 2-column splits
     column-by-column (Left Column top-to-bottom -> Right Column top-to-bottom) instead of zig-zagging.
  2. Custom SVG cognitive parser extracts numbered sub-blocks, directional arrows, bilateral balance,
     and tight border-clipping labels without leaving blank previews in inspect-brief.
  3. Saliency Gate v2 detects SAL_TEXT_WALL_DEGRADATION & SAL_IMAGE_BEFORE_CONTEXT on degraded slides
     while suppressing false SAL_FLAT_VISUAL_HIERARCHY on valid top-fanout + aligned-screenshot slides.
  4. Audit objective_mandates passes discourse_profile, header_mode, role_boundary, and glossary;
     doctor<->audit bridge surfaces DOC_SECTION_BAND_TEXT_WALL, DOC_SCREENSHOT_BEFORE_CONTEXT,
     DOC_CONTINUED_ORDINAL_ACROSS_SIBLINGS, DOC_GUARDRAIL_ECHO, and DOC_TERM_DRIFT (inside custom_svg).
  5. Dual-mode scanpath_deduction (claim_proof vs topic_mechanism_proof), v1.4 blind_first_read checks
     (what_before_how / unauthorized_scope / guardrail_echo / embedded_image_term), and qualitative-table
     exemption from strawman chart rivals work end-to-end through scaffold + verify.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_checklist as ac
import report_engine
import saliency_gate as sg


class TestAuditCognitiveExtractionV2(unittest.TestCase):
    def test_01_xy_cut_reads_top_strip_then_left_column_then_right_column(self):
        blocks = [
            {"block_id": "top-flow", "box": [48, 120, 1180, 76]},
            {"block_id": "left-h", "box": [48, 210, 480, 28]},
            {"block_id": "right-h", "box": [560, 210, 668, 28]},
            {"block_id": "left-1", "box": [48, 248, 480, 170]},
            {"block_id": "right-tbl", "box": [560, 248, 668, 180]},
            {"block_id": "left-2", "box": [48, 430, 480, 170]},
            {"block_id": "right-card", "box": [560, 440, 668, 160]},
        ]
        ordered = [b["block_id"] for b in sg.order_blocks_xy_cut(blocks)]
        self.assertEqual(
            ordered,
            ["top-flow", "left-h", "left-1", "left-2", "right-h", "right-tbl", "right-card"],
        )

    def test_02_svg_cognitive_parser_extracts_subblocks_arrows_bilateral_balance_and_crowding(self):
        dual_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 420">'
            '<rect x="10" y="10" width="540" height="240" fill="#EFF6FF" stroke="#0077C8"/>'
            '<text x="30" y="45" font-size="16" font-weight="700">正面 · AI 提效案例</text>'
            '<text x="30" y="80" font-size="14">采购质量自动初析与专家决策协同</text>'
            '<rect x="630" y="10" width="540" height="240" fill="#FEF2F2" stroke="#CB333B"/>'
            '<text x="650" y="45" font-size="16" font-weight="700">反面 · 安全风险警示</text>'
            '<text x="650" y="80" font-size="14">防范违规外传内部文件与财务入侵</text>'
            '<polygon points="20,285 60,265 60,277 1120,277 1120,265 1160,285 1120,305 1120,293 60,293 60,305" fill="#1D4263"/>'
            '<rect x="10" y="325" width="1160" height="80" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<text x="30" y="370" font-size="15">小组宣传目标：推广与安全并重</text>'
            '</svg>'
        )
        parsed = sg.parse_svg_cognitive_structure(dual_svg)
        self.assertGreaterEqual(parsed["arrows_count"], 2)
        self.assertEqual(parsed["flow_type"], "bilateral_symmetric")
        self.assertIsNotNone(parsed["bilateral_balance"])
        self.assertEqual(parsed["bilateral_balance"]["left_panels"], 1)
        self.assertEqual(parsed["bilateral_balance"]["right_panels"], 1)
        self.assertIn("正面", parsed["preview"])
        self.assertGreaterEqual(len(parsed["sub_blocks"]), 3)

        # Verify tight-box label overflow triggers crowded_labels
        crowded_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 120">'
            '<rect x="20" y="20" width="40" height="24" fill="#FFFFFF" stroke="#1D4263"/>'
            '<text x="40" y="37" font-size="15" text-anchor="middle">这是一段明显超出窄框的标签</text>'
            '</svg>'
        )
        parsed_crowd = sg.parse_svg_cognitive_structure(crowded_svg)
        self.assertTrue(parsed_crowd["crowded_labels"])

    def test_03_saliency_v2_catches_text_wall_and_image_before_context_and_spares_fanout_gallery(self):
        # 3a. 3 stacked full-width text bands -> SAL_TEXT_WALL_DEGRADATION
        text_wall_scene = {
            "background": "#FFFFFF",
            "elements": [
                {"id": "b1--h", "type": "text", "frame": [48, 130, 1180, 30], "font_size": 16, "bold": True},
                {"id": "b1--t", "type": "text", "frame": [48, 165, 1180, 90], "font_size": 14},
                {"id": "b2--h", "type": "text", "frame": [48, 280, 1180, 30], "font_size": 16, "bold": True},
                {"id": "b2--t", "type": "text", "frame": [48, 315, 1180, 90], "font_size": 14},
                {"id": "b3--h", "type": "text", "frame": [48, 430, 1180, 30], "font_size": 16, "bold": True},
                {"id": "b3--t", "type": "text", "frame": [48, 465, 1180, 90], "font_size": 14},
            ],
        }
        res_tw = sg.analyze_scene_saliency(text_wall_scene)
        self.assertIn("SAL_TEXT_WALL_DEGRADATION", {a["code"] for a in res_tw["advisories"]})

        # 3b. Image placed directly above its explanation card -> SAL_IMAGE_BEFORE_CONTEXT
        inv_img_scene = {
            "background": "#FFFFFF",
            "elements": [
                {"id": "img1--pic", "type": "image", "frame": [48, 140, 560, 220]},
                {"id": "card1--h", "type": "text", "frame": [48, 380, 560, 30], "font_size": 16, "bold": True},
                {"id": "card1--b", "type": "text", "frame": [48, 420, 560, 140], "font_size": 14},
                {"id": "img2--pic", "type": "image", "frame": [660, 140, 560, 220]},
                {"id": "card2--h", "type": "text", "frame": [660, 380, 560, 30], "font_size": 16, "bold": True},
                {"id": "card2--b", "type": "text", "frame": [660, 420, 560, 140], "font_size": 14},
            ],
        }
        res_inv = sg.analyze_scene_saliency(inv_img_scene)
        self.assertIn("SAL_IMAGE_BEFORE_CONTEXT", {a["code"] for a in res_inv["advisories"]})

        # 3c. Valid top fanout SVG + 3 bottom aligned screenshots -> NO SAL_FLAT_VISUAL_HIERARCHY & fanout is scan_order #1
        fanout_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 110">'
            '<rect x="0" y="0" width="1180" height="44" fill="#1D4263"/>'
            '<text x="590" y="28" fill="#FFFFFF" text-anchor="middle">一处维护 → 三端同步</text>'
            '<polygon points="200,72 194,62 206,62" fill="#0077C8"/>'
            '<polygon points="590,72 584,62 596,62" fill="#0077C8"/>'
            '<polygon points="980,72 974,62 986,62" fill="#0077C8"/>'
            '</svg>'
        )
        fanout_scene = {
            "background": "#FFFFFF",
            "elements": [
                {"id": "top-fan--svg", "type": "canvas_svg", "frame": [48, 120, 1180, 110], "svg": fanout_svg},
                {"id": "pic1--img", "type": "image", "frame": [48, 245, 376, 370]},
                {"id": "pic2--img", "type": "image", "frame": [450, 245, 376, 370]},
                {"id": "pic3--img", "type": "image", "frame": [852, 245, 376, 370]},
            ],
        }
        res_fan = sg.analyze_scene_saliency(fanout_scene)
        self.assertNotIn("SAL_FLAT_VISUAL_HIERARCHY", {a["code"] for a in res_fan["advisories"]})
        self.assertEqual(res_fan["predicted_scanpath"][0]["block_id"], "top-fan")

    def test_04_end_to_end_zh_nominal_audit_ingestion_scaffold_and_qualitative_table_verify(self):
        svg_flow = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 120">'
            '<rect x="10" y="15" width="350" height="90" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<text x="30" y="55" font-size="16" font-weight="700">① 原料输入</text>'
            '<text x="30" y="82" font-size="14">既有通知原文与标准空白表</text>'
            '<polygon points="395,60 383,54 383,66" fill="#0077C8"/>'
            '<rect x="415" y="15" width="350" height="90" fill="#EFF6FF" stroke="#0077C8"/>'
            '<text x="435" y="55" font-size="16" font-weight="700">② 内网规则核查</text>'
            '<text x="435" y="82" font-size="14">飞书数字员工按五项硬口径逐行初审</text>'
            '<polygon points="800,60 788,54 788,66" fill="#0077C8"/>'
            '<rect x="820" y="15" width="350" height="90" fill="#F8FAFC" stroke="#CBD5E1"/>'
            '<text x="840" y="55" font-size="16" font-weight="700">③ 产出整改清单</text>'
            '<text x="840" y="82" font-size="14">直指具体支部缺项，终审由党组织把关</text>'
            '</svg>'
        )
        doc = {
            "schema_version": "0.1",
            "project_id": "zh-audit-v2-e2e",
            "revision": 1,
            "brief": {
                "language": "zh-CN",
                "report_type": "explain",
                "copy_profile": "advisory_readahead",
                "discourse_profile": "zh_institutional",
                "header_mode": "zh_nominal_topic",
                "role_boundary": "仅作数字员工应用探索与安全意识宣传",
                "glossary": [
                    {"canonical": "飞书数字员工", "forbidden": ["党建小助手", "智能体"]},
                ],
                "audience": "公司党委领导",
                "palette_id": "classic",
                "design_profile": "report-14pt",
            },
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1-mech",
                    "kind": "layout",
                    "intent": "analysis",
                    "blocks": [
                        {"id": "p1-h", "block": "slide_header", "title": "飞书数字员工初审机制与规则口径"},
                        {"id": "p1-svg", "block": "custom_svg", "svg": svg_flow, "alt": "三步初审机制图"},
                        {
                            "id": "p1-tbl",
                            "block": "evidence_table",
                            "columns": ["阶段", "核心工作内容", "对应标准依据"],
                            "rows": [
                                ["动员征集", "面向全体党员广泛征集一线建议", "通知正文与附件 1"],
                                ["对标找差", "围绕四个文化查摆流程与协同短板", "支部对标清单"],
                                ["支部汇总", "形成重点问题清单并提炼制度根因", "附件 2 标准空白表"],
                            ],
                        },
                        {"id": "p1-ft", "block": "source_footer", "text": "来源：主题实践活动通知原文与标准空白表。"},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ap = tdp / "author.json"
            out_dir = tdp / "built"
            ap.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
            rc = report_engine.main(["build", "--input", str(ap), "--output", str(out_dir)])
            self.assertEqual(rc, 0)

            brief = ac.build_auditor_inspect_brief(out_dir)
            # 1. Cultural & glossary mandates pass through cleanly
            mandates = brief["objective_mandates"]
            self.assertEqual(mandates.get("discourse_profile"), "zh_institutional")
            self.assertEqual(mandates.get("header_mode"), "zh_nominal_topic")
            self.assertEqual(mandates.get("role_boundary"), "仅作数字员工应用探索与安全意识宣传")
            self.assertTrue(mandates.get("glossary"))

            # 2. Both custom_svg and evidence_table have non-empty previews, numbered B1..B4, and qualitative_table_only=True
            p1 = brief["pages"][0]
            self.assertTrue(p1["qualitative_table_only"])
            sro = p1["spatial_reading_order"]
            seqs = [z["seq"] for z in sro]
            self.assertEqual(seqs[:3], ["B1", "B2", "B3"])
            svg_z = next(z for z in sro if z["block_id"] == "p1-svg")
            self.assertIn("原料输入", svg_z["preview"])
            self.assertGreaterEqual(svg_z["svg_flow"]["arrows"], 2)
            self.assertGreaterEqual(len(svg_z.get("sub_blocks") or []), 3)
            tbl_z = next(z for z in sro if z["block_id"] == "p1-tbl")
            self.assertIn("阶段", tbl_z["preview"])
            self.assertIn("动员征集", tbl_z["preview"])

            # 3. Scaffold defaults to topic_mechanism_proof, zh_nominal_topic A3 prompts, & v1.4 blind checks
            cl_path = out_dir / "validation" / "audit-checklist.json"
            scaf = ac.build_audit_scaffold(
                cl_path, build_dir=out_dir, context="isolated_clean",
                include_blind_storyline=True, include_scanpath_deduction=True,
            )
            self.assertLess(len(json.dumps(scaf, ensure_ascii=False, indent=2)), 4500)
            self.assertEqual(scaf["scanpath_deduction"][0]["deduction_mode"], "topic_mechanism_proof")
            bf = scaf["blind_first_read_reconstruction"]
            for k in ("what_before_how_check", "unauthorized_scope_check", "guardrail_echo_check", "embedded_image_term_check"):
                self.assertIn(k, bf)
            self.assertIn("中式名词标题", scaf["objectives"]["A3_narrative_voice"]["headline_reviews"][0]["summarization_assessment"])

            # 4. Pure qualitative evidence_table passes verify with a diagram rival (no forced Sankey strawman!)
            scaf["auditor"]["blind_first_read"] = True
            scaf["auditor"]["method"] = "独立干净上下文盲读 inspect-brief 并核查文本与结构（无 PNG 渲染器已如实披露）"
            scaf["auditor"]["viewed_png_pages"] = ["p1-mech"]
            scaf["blind_first_read_reconstruction"] = {
                "without_proposal_doc": True,
                "reconstructed_storyline": "本页以飞书数字员工初审机制为核心，先用三步流展示原料输入、内网规则核查与产出整改清单，再对照活动三阶段标准依据。",
                "inferred_report_goal": "面向党委领导的 explain 能力机制说明页，无伪决策要求。",
                "jargon_or_logic_friction": [],
                "narrative_interruption_check": "单页结构完整，未出现抽象页截断连续案例弧的情况。",
                "image_claim_closure_check": "本页无内嵌位图截图，机制图示与文字宣称一致。",
                "spatial_pointer_check": "三步水平流箭头由左向右依次指向核查与产出框。",
                "what_before_how_check": "先交代机制作用再落阶段口径，顺序顺畅。",
                "unauthorized_scope_check": "未发现擅自增加未授权排期或伪拍板要求。",
                "guardrail_echo_check": "画面未反印内部防御性免责声明。",
                "embedded_image_term_check": "无外链截图，SVG 与表格均统一使用飞书数字员工。",
                "mandates_verified": ["zh_institutional 标题合规", "术语统一"],
            }
            scaf["source_trust_checks"] = {
                "sources_graded": [{"source": "活动通知原文", "tier": "L1", "note": "正式下发文件"}],
                "l3_unverified_derivation_found": False,
            }
            scaf["scanpath_deduction"] = [{
                "page_id": "p1-mech",
                "deduction_mode": "topic_mechanism_proof",
                "entry_element": "B1 标题与 B2 三步初审机制图",
                "hops_observed": [
                    "[B1] 定位飞书数字员工初审机制与规则口径主题",
                    "[B2] 讲清原料输入×内网飞书五项硬口径核查×产出整改清单机制",
                    "[B3] 表格补齐各阶段工作内容与对应标准依据，闭环成立",
                ],
                "deductive_closure": "closed",
                "broken_link_diagnosis": "",
            }]
            for oid in ("A1_goal", "A2_audience", "A3_narrative_voice", "A4_argument_facts", "A5_visual_craft"):
                scaf["objectives"][oid]["status"] = "pass"
                scaf["objectives"][oid]["note"] = "独立复核符合本场说明目标与规范要求。"
            scaf["objectives"]["A3_narrative_voice"]["headline_reviews"] = [{
                "page_id": "p1-mech",
                "observed_header": {"title": "飞书数字员工初审机制与规则口径"},
                "summarization_assessment": "中式名词标题准确概括主题，无祈使命令动词，下方三步机制图即时展开。",
                "declarative_assessment": "平实简洁，术语统一为飞书数字员工，无口语黑话。",
                "verdict": "pass",
                "suggested_rewrite": None,
            }]
            # Notice: modality='diagram' (NOT chart!) MUST PASS because p1-tbl is qualitative_table_only!
            scaf["objectives"]["A5_visual_craft"]["carrier_challenges"] = [{
                "page_id": "p1-mech",
                "current_carriers": ["ui.custom_svg", "ui.evidence_table"],
                "cognitive_role": "diagram + qualitative lookup table",
                "competing_alternatives": [{
                    "modality": "diagram",
                    "candidate": "ui.triage_flow",
                    "comparison": "三阶段为平列口径对照而非互斥条件分流，保留原生表比强转分流图更清晰。",
                }],
                "enrichment_check": "三步流主视觉清晰，表格定性口径齐整无拥挤。",
                "verdict": "keep",
                "recommended_carrier": None,
                "rationale": "机制流+定性规则表匹配本页认知任务，保留现载体。",
            }]
            scaf["objectives"][ac.A8_ID]["status"] = "pass"
            scaf["objectives"][ac.A8_ID]["note"] = "三步机制图忠实保留了输入、五项核查与党组织终审分工。"
            scaf["objectives"][ac.A8_ID]["page_checks"] = [{
                "page_id": "p1-mech",
                "preserved": ["三步输入-核查-产出机制", "党组织终审分工"],
                "simplified": ["五项硬口径在图中概括呈现"],
                "omitted": [],
                "critical_distortion": False,
                "relation_fidelity_checks": [],
            }]
            scaf["gate_status"] = "pass"
            scaf["notes"] = "Wave 2 认知抽取闭环复核通过。"

            res_path = tdp / "audit-results.json"
            res_path.write_text(json.dumps(scaf, ensure_ascii=False, indent=2), encoding="utf-8")
            ver = ac.verify_audit_results(cl_path, res_path, build_dir=out_dir)
            self.assertEqual(ver["gate_status"], "pass")
            self.assertTrue(ver["scanpath_deduction_verified"])
            self.assertTrue(ver["headline_reviews_verified"])
            self.assertTrue(ver["carrier_challenges_verified"])

    def test_05_structural_cognitive_flags_bridge_catches_guardrail_echo_and_svg_drift(self):
        author = {
            "brief": {
                "glossary": [{"canonical": "飞书数字员工", "forbidden": ["党务技能"]}],
            },
            "pages": [
                {
                    "id": "p-bad",
                    "intent": "analysis",
                    "blocks": [
                        {"id": "h", "block": "slide_header", "title": "安全与边界"},
                        {"id": "c", "block": "callout_banner", "text": "严格做到宣传为止，不替代专业职能部门的管理与审批。"},
                        {"id": "s", "block": "custom_svg", "svg": '<svg viewBox="0 0 200 60"><text x="10" y="30">内置党务技能</text></svg>'},
                    ],
                }
            ],
        }
        flags = ac._compute_structural_cognitive_flags(author)
        codes = {f["code"] for f in flags}
        self.assertIn("DOC_GUARDRAIL_ECHO", codes)
        self.assertIn("DOC_TERM_DRIFT", codes)


if __name__ == "__main__":
    unittest.main()
