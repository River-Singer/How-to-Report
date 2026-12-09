"""v0.33.0 regression tests: multi-entity relationship topology, multi-dimensional comparison & pairwise relationship matrix."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

from presentation_copy_budget import copy_budget
from presentation_compiler import build_project
from presentation_library import profile_identity
from presentation_ui_blocks import UI_BLOCKS, ui_block_catalog
from presentation_visual_router import route_visual
import ppt_runtime
from report_ppt import TemplateInputError


class TestV033RelationAndComparisonTemplates(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _base_doc(self, project_id: str, pages: list[dict]) -> dict:
        return {
            "schema_version": "0.1",
            "project_id": project_id,
            "revision": 1,
            "brief": {
                "audience": "经营班子",
                "decision_goal": "审定多主体协作拓扑与方案多维对比结论",
                "design_profile": profile_identity(),
                "palette_id": "classic",
            },
            "sources": [],
            "facts": {},
            "pages": pages,
        }

    def test_three_new_blocks_registered_and_discoverable(self):
        self.assertGreaterEqual(len(UI_BLOCKS), 71)
        for bid in ("ui.entity_topology", "ui.dimension_compare", "ui.relationship_matrix"):
            rec = ui_block_catalog(bid)
            self.assertEqual(rec["id"], bid)
            self.assertTrue(rec.get("logic_relation"))
            self.assertTrue(rec.get("elastic_variants"))
            self.assertTrue(rec.get("when_to_use"))
            self.assertTrue(rec.get("when_not_to_use"))
            self.assertTrue(rec.get("focus_cue"))

        # CLI discover --logic matches the new templates
        res = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(SCRIPTS / "report_engine.py"), "discover", "--logic", "多主体"],
            capture_output=True, text=True, check=True,
        )
        ids = {b["id"] for b in json.loads(res.stdout)["ui_blocks"]}
        self.assertIn("ui.entity_topology", ids)

    def test_visual_router_routes_relation_and_comparison_intents(self):
        def _top3(res: dict) -> list[str]:
            out = [res["primary_recommendation"]["target"]]
            out.extend(a["target"] for a in res.get("alternatives", [])[:2])
            return out

        r1 = route_visual("多主体关系拓扑：展示母公司、独立子公司与外部合作方的单主体与双主体关联架构")
        self.assertEqual(r1["primary_recommendation"]["target"], "ui.entity_topology")

        r2 = route_visual("三个技术方案在成本、周期、风险、扩展性四个维度的多维对比横评与优劣势评分")
        self.assertIn("ui.dimension_compare", _top3(r2), f"Expected dimension_compare in {_top3(r2)}")

        r3 = route_visual("四个部门与系统之间的两两关联边界与接口依赖矩阵 RACI 映射")
        self.assertIn("ui.relationship_matrix", _top3(r3), f"Expected relationship_matrix in {_top3(r3)}")

    def test_full_deck_compilation_export_and_copy_budget_pass(self):
        p1 = {
            "id": "p1-entity-topo",
            "kind": "layout",
            "intent": "architecture",
            "section": "main",
            "job": "呈现多主体分离后的关联拓扑",
            "notes": "子公司拆分独立后，需新建与母公司及合作方 A 的双向接口。",
            "blocks": [
                {
                    "id": "hdr1", "block": "slide_header",
                    "kicker": "TO-BE · 多主体协同拓扑",
                    "title": "独立子公司接口边界拓扑",
                    "takeaway": "子公司独立后原有链路不受影响，新增两条确认待建双向接口",
                },
                {
                    "id": "et1", "block": "entity_topology",
                    "title": "目标态跨主体协作网络 · 双主体模式",
                    "status_badge": "双主体目标态",
                    "header_tone": "focus",
                    "nodes": [
                        {
                            "id": "hq", "label": "母公司主体", "tone": "host", "icon": "building",
                            "subtitle": "主体 1", "col": 1, "row": 0,
                            "children": [
                                {"label": "研发线", "sublabel": "R&D"},
                                {"label": "成本控", "sublabel": "Cost"},
                            ],
                        },
                        {
                            "id": "sub", "label": "独立子公司", "tone": "focus",
                            "subtitle": "独立主体 2", "detail": "完成组织与系统拆分",
                            "col": 0, "row": 1,
                        },
                        {
                            "id": "partner_a", "label": "研发合作方 A", "icon": "briefcase",
                            "subtitle": "联合平台研发", "col": 1, "row": 2,
                        },
                        {
                            "id": "tech_b", "label": "技术中心 B", "icon": "globe",
                            "subtitle": "基础架构输出", "col": 2, "row": 0,
                        },
                        {
                            "id": "peer_c", "label": "兄弟单位 C", "icon": "users", "tone": "muted",
                            "subtitle": "潜在协同范围", "col": 2, "row": 2,
                        },
                    ],
                    "edges": [
                        {"from": "hq", "to": "tech_b", "label": "已连通", "tone": "neutral", "style": "solid"},
                        {"from": "hq", "to": "partner_a", "label": "已连通", "tone": "neutral", "style": "solid"},
                        {"from": "hq", "to": "peer_c", "label": "潜在未连", "tone": "muted", "style": "dashed"},
                        {"from": "hq", "to": "sub", "label": "确认待建", "tone": "focus", "style": "dashed", "route": "elbow_v"},
                        {"from": "sub", "to": "partner_a", "label": "确认待建", "tone": "focus", "style": "dashed", "route": "elbow_v"},
                    ],
                },
                {"id": "ft1", "block": "source_footer", "text": "来源：多主体协同治理方案底稿。"},
            ],
        }

        p2 = {
            "id": "p2-dim-compare",
            "kind": "layout",
            "intent": "comparison",
            "section": "main",
            "job": "三条产品线在四个维度的横评对比",
            "notes": "C 路线受双主体边界影响最大，需优先明确关联方治理接口。",
            "blocks": [
                {
                    "id": "hdr2", "block": "slide_header",
                    "kicker": "多维对比 · 三类产品路线",
                    "title": "产品线跨主体协同维度对比",
                    "takeaway": "三条路线在协作主体与拆分影响差异显著，路线 C 需全面转关联方协同",
                },
                {
                    "id": "dc1", "block": "dimension_compare",
                    "corner_label": "评估维度",
                    "entities": [
                        {"name": "路线 A · 联合平台", "subtitle": "合作方 A 驱动", "icon": "briefcase"},
                        {"name": "路线 B · 全球架构", "subtitle": "技术中心 B 驱动", "icon": "globe"},
                        {"name": "路线 C · 独立新品牌", "subtitle": "子公司深度参与", "icon": "layers", "tone": "focus", "tag": "重点受影响"},
                    ],
                    "dimensions": [
                        {
                            "label": "主要合作方",
                            "cells": [
                                {"text": "母公司研发 + 合作方 A"},
                                {"text": "母公司研发 + 技术中心 B"},
                                {"text": "母公司成本 + 子公司 + 合作方 A", "tone": "focus"},
                            ],
                        },
                        {
                            "label": "流程独立度",
                            "cells": [
                                {"score": 4, "text": "成熟单主体流程"},
                                {"score": 5, "text": "既有规范完备"},
                                {"score": 2, "tone": "risk", "text": "原属内部部门"},
                            ],
                        },
                        {
                            "label": "拆分影响评估",
                            "cells": [
                                {"tag": "基本无影响", "tone": "success", "text": "沿用既有外部通道"},
                                {"tag": "零影响", "tone": "success", "text": "子公司暂不参与"},
                                {"tag": "边界切换", "tone": "focus", "text": "三方均转关联方协同"},
                            ],
                        },
                    ],
                },
                {"id": "ft2", "block": "source_footer", "text": "来源：产品组合与组织边界盘点。"},
            ],
        }

        p3 = {
            "id": "p3-rel-matrix",
            "kind": "layout",
            "intent": "architecture",
            "section": "main",
            "job": "四主体两两关联边界全览矩阵",
            "notes": "对角线留白退灰，清晰标出两组确认待建关联方接口。",
            "blocks": [
                {
                    "id": "hdr3", "block": "slide_header",
                    "kicker": "关联矩阵 · 成对边界映射",
                    "title": "四主体成对协作关系矩阵",
                    "takeaway": "母公司既有对外接口保持不变，子公司独立后新增两组关联方接口",
                },
                {
                    "id": "rm1", "block": "relationship_matrix",
                    "corner_label": "主体 \\ 关联方",
                    "rows": [
                        {"label": "母公司"},
                        {"label": "独立子公司", "tone": "focus"},
                        {"label": "合作方 A"},
                        {"label": "技术中心 B"},
                    ],
                    "columns": ["母公司", "独立子公司", "合作方 A", "技术中心 B"],
                    "cells": [
                        [{"tone": "self"}, {"label": "确认待建", "tone": "focus", "style": "dashed"}, {"label": "已连通", "tone": "success"}, {"label": "已连通", "tone": "success"}],
                        [{"label": "确认待建", "tone": "focus", "style": "dashed"}, {"tone": "self"}, {"label": "确认待建", "tone": "focus", "style": "dashed"}, {"label": "暂不参与", "tone": "muted", "style": "dashed"}],
                        [{"label": "已连通", "tone": "success"}, {"label": "确认待建", "tone": "focus", "style": "dashed"}, {"tone": "self"}, {"label": "—", "tone": "muted"}],
                        [{"label": "已连通", "tone": "success"}, {"label": "暂不参与", "tone": "muted", "style": "dashed"}, {"label": "—", "tone": "muted"}, {"tone": "self"}],
                    ],
                    "legend": [
                        {"label": "已连通", "tone": "success"},
                        {"label": "确认待建关联", "tone": "focus"},
                        {"label": "未关联 / 暂不参与", "tone": "muted"},
                    ],
                },
                {"id": "ft3", "block": "source_footer", "text": "来源：目标态双主体协作边界梳理。"},
            ],
        }

        doc = self._base_doc("v033-relations-demo", [p1, p2, p3])
        built = self.root / "built"
        receipt = build_project(doc, built, geometry_policy="computed")
        used_blocks = set(receipt["asset_usage"]["ui_blocks"])
        self.assertTrue({"ui.entity_topology", "ui.dimension_compare", "ui.relationship_matrix"}.issubset(used_blocks))

        # Check SVG output & ppt_runtime geometry + 9pt floor + PPTX export
        chk = ppt_runtime.check_project(built, built / "tokens.json")
        self.assertEqual(chk["status"], "pass", json.dumps(chk, ensure_ascii=False))
        pptx_out = self.root / "v033_demo.pptx"
        exp = ppt_runtime.export_project(built, pptx_out, built / "tokens.json")
        self.assertEqual(exp["status"], "pass", json.dumps(exp, ensure_ascii=False))
        self.assertEqual(exp["counts"]["slides"], 3)

        # Copy budget recognizes all 3 new blocks as genuine visual topologies (zero visual/text-wall flags)
        cb = copy_budget(doc)
        self.assertEqual(cb["visual_flagged_pages"], [])
        self.assertEqual(cb["deck_visual_flags"], [])

    def test_invalid_inputs_fail_loudly(self):
        # entity_topology referencing unknown edge endpoint
        bad_topo = self._base_doc("bad-topo", [{
            "id": "p1", "kind": "layout",
            "blocks": [{
                "id": "et", "block": "entity_topology",
                "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                "edges": [{"from": "a", "to": "missing_node", "label": "bad"}],
            }],
        }])
        with self.assertRaises(TemplateInputError):
            build_project(bad_topo, self.root / "bad_topo", geometry_policy="computed")

        # dimension_compare row cell count mismatch
        bad_cmp = self._base_doc("bad-cmp", [{
            "id": "p1", "kind": "layout",
            "blocks": [{
                "id": "dc", "block": "dimension_compare",
                "entities": [{"name": "A"}, {"name": "B"}],
                "dimensions": [{"label": "成本", "cells": [{"text": "only one"}]}],
            }],
        }])
        with self.assertRaises(TemplateInputError):
            build_project(bad_cmp, self.root / "bad_cmp", geometry_policy="computed")

        # relationship_matrix cell grid mismatch
        bad_mat = self._base_doc("bad-mat", [{
            "id": "p1", "kind": "layout",
            "blocks": [{
                "id": "rm", "block": "relationship_matrix",
                "rows": [{"label": "A"}, {"label": "B"}],
                "columns": ["A", "B"],
                "cells": [[{"label": "ok"}]],
            }],
        }])
        with self.assertRaises(TemplateInputError):
            build_project(bad_mat, self.root / "bad_mat", geometry_policy="computed")

    def test_icon_macro_centering_bugfix(self):
        """<icon/> defaults to center-anchor for both cx/cy and bare x/y so icons never drift off circular badges."""
        import re
        from presentation_canvas_svg import lower_canvas_svg

        def _icon_bbox_center(svg_markup: str) -> tuple[float, float]:
            elem, _, _ = lower_canvas_svg({"id": "ic-test", "svg": svg_markup}, [0, 0, 100, 100], {})
            xs, ys = [], []
            for node in elem.iter():
                tag = node.tag.split("}")[-1] if "}" in node.tag else node.tag
                if tag == "path":
                    d = node.get("d") or ""
                    nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", d)]
                    xs.extend(nums[0::2])
                    ys.extend(nums[1::2])
            self.assertTrue(xs and ys, "icon must lower to vector paths")
            return (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0

        for icon_name in ("globe", "briefcase", "building", "users"):
            cx1, cy1 = _icon_bbox_center(
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
                f'<circle cx="50" cy="50" r="15" fill="#F0F4F8"/>'
                f'<icon name="{icon_name}" cx="50" cy="50" size="16" color="#333F48"/></svg>'
            )
            self.assertAlmostEqual(cx1, 50.0, delta=0.8, msg=f"{icon_name} cx/cy X center")
            self.assertAlmostEqual(cy1, 50.0, delta=0.8, msg=f"{icon_name} cx/cy Y center")

            # Bare x/y without anchor="top-left" must ALSO dead-center on (50, 50)!
            cx2, cy2 = _icon_bbox_center(
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
                f'<circle cx="50" cy="50" r="15" fill="#F0F4F8"/>'
                f'<icon name="{icon_name}" x="50" y="50" size="16" color="#333F48"/></svg>'
            )
            self.assertAlmostEqual(cx2, 50.0, delta=0.8, msg=f"{icon_name} bare x/y X center")
            self.assertAlmostEqual(cy2, 50.0, delta=0.8, msg=f"{icon_name} bare x/y Y center")

        # Explicit anchor="top-left" preserves top-left placement
        cx3, cy3 = _icon_bbox_center(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            '<icon name="globe" x="50" y="50" size="16" anchor="top-left" color="#333F48"/></svg>'
        )
        self.assertAlmostEqual(cx3, 58.0, delta=0.8)
        self.assertAlmostEqual(cy3, 58.0, delta=0.8)


if __name__ == "__main__":
    unittest.main()
