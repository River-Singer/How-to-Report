"""Tests for think-cell benchmark charts, Excel/CSV refresh, 9 flow/gantt/topology blocks & template bridge."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src" / "how-to-report"
SHARED = PROJECT / "skill-src" / "shared"
SCRIPTS = OWN / "scripts"
ENGINE = SCRIPTS / "report_engine.py"

sys.path[:0] = [str(SCRIPTS), str(SHARED / "scripts")]

import ppt_runtime  # noqa: E402
from presentation_chart_assets import chart_story, compute_waterfall_model  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_data_links import DataLinkError, SCHEMA as REFRESH_SCHEMA, refresh_document_links  # noqa: E402
from presentation_document import resolve_text, resolve_value  # noqa: E402
from presentation_layout import lower_layout_page  # noqa: E402
from presentation_library import profile_identity, resolve_profile_tokens  # noqa: E402
from presentation_svg import SceneRenderer  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS, lower_ui_block  # noqa: E402
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, load_template  # noqa: E402

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"


def _run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(ENGINE), *args],
        cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
    )


def _col_letters(idx: int) -> str:
    out = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(ord("A") + rem) + out
    return out


def _write_xlsx(path: Path, sheets: dict[str, list[list[object]]]) -> None:
    """Create a valid minimal .xlsx workbook with pure stdlib.

    Cell tuple forms supported:
      ("formula", "=B2+B3", 500) -> cached formula cell
      ("uncached_formula", "=B2+B3") -> uncached formula cell (no <v>)
    """
    shared_strings: list[str] = []
    ss_idx: dict[str, int] = {}

    def intern(s: str) -> int:
        if s not in ss_idx:
            ss_idx[s] = len(shared_strings)
            shared_strings.append(s)
        return ss_idx[s]

    sheet_entries = []
    sheet_xmls = {}
    for s_i, (sname, rows) in enumerate(sheets.items(), 1):
        sheet_entries.append((s_i, sname, f"worksheets/sheet{s_i}.xml"))
        row_xml = []
        for r_i, row in enumerate(rows, 1):
            cells = []
            for c_i, val in enumerate(row):
                ref = f"{_col_letters(c_i)}{r_i}"
                if val is None:
                    continue
                if isinstance(val, tuple) and val[0] == "formula":
                    cells.append(f'<c r="{ref}"><f>{val[1]}</f><v>{val[2]}</v></c>')
                elif isinstance(val, tuple) and val[0] == "uncached_formula":
                    cells.append(f'<c r="{ref}"><f>{val[1]}</f></c>')
                elif isinstance(val, (int, float)) and not isinstance(val, bool):
                    cells.append(f'<c r="{ref}"><v>{val}</v></c>')
                else:
                    idx = intern(str(val))
                    cells.append(f'<c r="{ref}" t="s"><v>{idx}</v></c>')
            row_xml.append(f'<row r="{r_i}">{"".join(cells)}</row>')
        sheet_xmls[f"xl/worksheets/sheet{s_i}.xml"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(row_xml)}</sheetData></worksheet>'
        )

    wb_sheets = "".join(
        f'<sheet name="{name}" sheetId="{sid}" r:id="rId{sid}"/>'
        for sid, name, _ in sheet_entries
    )
    wb_rels = "".join(
        f'<Relationship Id="rId{sid}" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="{target}"/>'
        for sid, _, target in sheet_entries
    )
    ss_items = "".join(f"<si><t>{s}</t></si>" for s in shared_strings)

    with ZipFile(path, "w") as zf:
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{wb_sheets}</sheets></workbook>",
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{wb_rels}</Relationships>",
        )
        zf.writestr(
            "xl/sharedStrings.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{ss_items}</sst>',
        )
        for member, content in sheet_xmls.items():
            zf.writestr(member, content)


class ThinkCellAndTopologiesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template(DEFAULT_TEMPLATE, resolve_profile_tokens(chart_story("bar"), None))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="htr-thinkcell-topo-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def _render_chart_svg(self, key: str, data: dict, options: dict | None = None) -> str:
        author = chart_story(key, data, options)
        scene, _ = lower_layout_page(author["pages"][0], {}, (1280, 720), self.tokens)
        svg, _, _ = SceneRenderer(scene, self.tokens, None, resolve_text, resolve_value, {}).render()
        return svg

    def _base_doc(self, project_id: str, pages: list[dict], *, facts: dict | None = None, data_links: list | None = None):
        doc = {
            "schema_version": "0.1",
            "project_id": project_id,
            "revision": 1,
            "brief": {"audience": "经营班子", "design_profile": profile_identity(), "palette_id": "classic"},
            "sources": [],
            "facts": facts or {},
            "pages": pages,
        }
        if data_links is not None:
            doc["data_links"] = data_links
        return doc

    # ------------------------------------------------------------------
    # 1. think-cell Stacked Waterfall, Multi-Comparison & Span Brackets
    # ------------------------------------------------------------------
    def _prd_fig1_waterfall(self, fee1: int = 200) -> dict:
        return {
            "unit": "万元",
            "steps": [
                {
                    "id": "start", "label": "原成本", "kind": "start",
                    "segments": [
                        {"id": "mgmt", "label": "管理层", "value": 2000},
                        {"id": "staff", "label": "基层", "value": 3000},
                    ],
                },
                {"id": "mgmt_chg", "label": "管理层变动", "kind": "delta", "value": 0, "series": "mgmt"},
                {"id": "staff_cut", "label": "基层精简", "kind": "delta", "value": -1000, "series": "staff"},
                {"id": "sub_base", "label": "调整后基盘", "kind": "subtotal"},
                {"id": "fee1", "label": "新增费用1", "kind": "delta", "value": fee1, "series": "new_fee", "series_label": "新增费用"},
                {"id": "fee2", "label": "新增费用2", "kind": "delta", "value": 150, "series": "new_fee", "series_label": "新增费用"},
                {"id": "fee3", "label": "新增费用3", "kind": "delta", "value": 150, "series": "new_fee", "series_label": "新增费用"},
                {"id": "end", "label": "期末成本", "kind": "total"},
            ],
            "comparisons": [
                {"from": "start", "to": "end", "label": "净节省"},
            ],
            "brackets": [
                {"id": "new_fees", "from": "fee1", "to": "fee3", "label": "新增费用小计"},
            ],
        }

    def test_thinkcell_stacked_waterfall_recalculates_exact_prd_fig1_and_exports(self):
        # Baseline: 5000 -> 4500 (mgmt=2000, staff=2000, new_fee=500), diff -500 (-10%), bracket +500
        m1 = compute_waterfall_model(self._prd_fig1_waterfall(200))
        self.assertEqual(m1["columns"]["start"].level, Decimal("5000"))
        self.assertEqual(m1["columns"]["sub_base"].level, Decimal("4000"))
        self.assertEqual(m1["columns"]["end"].level, Decimal("4500"))
        end_segs_v1 = {sid: val for sid, _, val in m1["columns"]["end"].segments}
        self.assertEqual(end_segs_v1, {"mgmt": Decimal("2000"), "staff": Decimal("2000"), "new_fee": Decimal("500")})
        self.assertEqual(m1["comparisons"][0]["change"], Decimal("-500"))
        self.assertEqual(m1["comparisons"][0]["percent"], Decimal("-10"))
        self.assertEqual(m1["brackets"][0]["total"], Decimal("500"))

        # Edit fee1: 200 -> 300 -> end=4600, new_fee=600, mgmt=2000, diff=-400 (-8%), bracket=+600
        m2 = compute_waterfall_model(self._prd_fig1_waterfall(300))
        self.assertEqual(m2["columns"]["end"].level, Decimal("4600"))
        end_segs_v2 = {sid: val for sid, _, val in m2["columns"]["end"].segments}
        self.assertEqual(end_segs_v2, {"mgmt": Decimal("2000"), "staff": Decimal("2000"), "new_fee": Decimal("600")})
        self.assertEqual(m2["comparisons"][0]["change"], Decimal("-400"))
        self.assertEqual(m2["comparisons"][0]["percent"], Decimal("-8"))
        self.assertEqual(m2["brackets"][0]["total"], Decimal("600"))

        # Insert an extra delta step inside bracket -> anchors follow stable IDs
        inserted = self._prd_fig1_waterfall(300)
        inserted["steps"].insert(5, {"id": "fee_extra", "label": "合规费", "kind": "delta", "value": 50, "series": "new_fee", "series_label": "新增费用"})
        m3 = compute_waterfall_model(inserted)
        self.assertEqual(m3["columns"]["end"].level, Decimal("4650"))
        self.assertEqual(m3["brackets"][0]["total"], Decimal("650"))
        self.assertIn("fee_extra", m3["brackets"][0]["step_ids"])

        # End-to-end build & PPTX export via ui.budget_bridge passthrough
        wf_data = self._prd_fig1_waterfall(200)
        doc = self._base_doc("tc-wf-e2e", [{
            "id": "p1", "kind": "layout",
            "blocks": [
                {"id": "hdr", "block": "slide_header", "title": "组织优化后总成本净降 500 万元（-10%）"},
                {"id": "br", "block": "budget_bridge", "unit": "万元",
                 "steps": wf_data["steps"], "comparisons": wf_data["comparisons"], "brackets": wf_data["brackets"]},
            ],
        }])
        out = self.root / "tc_wf_built"
        build_project(doc, out, geometry_policy="computed")
        svg = (out / "svg_output/01_p1.svg").read_text(encoding="utf-8")
        self.assertIn("新增费用小计", svg)
        self.assertIn("净节省", svg)
        self.assertIn("4500", svg)
        self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
        self.assertEqual(ppt_runtime.export_project(out, self.root / "tc_wf.pptx", out / "tokens.json")["status"], "pass")

    def test_thinkcell_waterfall_negative_gates(self):
        # 1. Start value mismatch vs segment sum
        bad_sum = self._prd_fig1_waterfall(200)
        bad_sum["steps"][0]["value"] = 4900
        with self.assertRaisesRegex(TemplateInputError, "sum of segments"):
            compute_waterfall_model(bad_sum)

        # 2. Segment balance pushed below zero
        bad_neg = self._prd_fig1_waterfall(200)
        bad_neg["steps"][2]["value"] = -4000
        with self.assertRaisesRegex(TemplateInputError, "cannot be negative"):
            compute_waterfall_model(bad_neg)

        # 3. Missing series on delta when start is stacked
        bad_noseries = self._prd_fig1_waterfall(200)
        del bad_noseries["steps"][2]["series"]
        with self.assertRaisesRegex(TemplateInputError, "requires 'series'"):
            compute_waterfall_model(bad_noseries)

        # 4. Bracket covering subtotal/total bar rejected
        bad_br = self._prd_fig1_waterfall(200)
        bad_br["brackets"] = [{"from": "staff_cut", "to": "fee1", "label": "跨小计非法"}]
        with self.assertRaisesRegex(TemplateInputError, "only cover delta steps"):
            compute_waterfall_model(bad_br)

    # ------------------------------------------------------------------
    # 2. Category / Stacked Column / Combo Annotations & Y-Axis Formatting
    # ------------------------------------------------------------------
    def test_category_annotations_diff_cagr_show_totals_and_non_scientific_y_axis(self):
        data = {
            "categories": ["2023", "2024", "2025", "2026E"],
            "series": [
                {"name": "直营大区", "values": [740, 880, 1060, 1280]},
                {"name": "代理商大区", "values": [460, 490, 530, 580]},
            ],
            "unit": "万元",
            "annotations": [
                {"type": "cagr", "from": "2023", "to": "2026E", "periods": 3, "series": "total", "label": "总收入 CAGR"},
                {"type": "diff", "from": "2025", "to": "2026E", "series": "total", "label": "年度净增"},
            ],
        }
        svg = self._render_chart_svg("stacked-column-bar", data, {"show_totals": True})
        self.assertIn("总收入 CAGR", svg)
        self.assertIn("+15.7%", svg)
        self.assertIn("年度净增", svg)
        self.assertIn("+270", svg)
        self.assertIn("1860", svg)
        self.assertNotIn("e+03", svg.lower())

        # Negative gates: CAGR on non-positive value, bad periods, total on non-stacked chart
        bad_cagr = {
            "categories": ["2023", "2026E"],
            "series": [{"name": "净利", "values": [-100, 200]}],
            "annotations": [{"type": "cagr", "from": "2023", "to": "2026E", "periods": 3}],
        }
        with self.assertRaisesRegex(TemplateInputError, "positive start and end"):
            self._render_chart_svg("column", bad_cagr, {})

        bad_periods = deepcopy(data)
        bad_periods["annotations"][0]["periods"] = 0
        with self.assertRaisesRegex(TemplateInputError, "positive integer"):
            self._render_chart_svg("stacked-column-bar", bad_periods, {})

        bad_total_ref = {
            "categories": ["Q1", "Q2"],
            "series": [{"name": "A", "values": [100, 120]}],
            "annotations": [{"type": "diff", "from": "Q1", "to": "Q2", "series": "total"}],
        }
        with self.assertRaisesRegex(TemplateInputError, "only applies to stacked-column-bar"):
            self._render_chart_svg("column", bad_total_ref, {})

    # ------------------------------------------------------------------
    # 3. External Excel (.xlsx) & CSV Explicit Data Refresh
    # ------------------------------------------------------------------
    def test_external_xlsx_and_csv_refresh_cli_and_negative_gates(self):
        xlsx = self.root / "budget.xlsx"
        _write_xlsx(xlsx, {
            "CostBridge": [
                ["fact_id", "value"],
                ["mgmt_start", 2000],
                ["staff_start", 3000],
                ["new_fee_1", ("formula", "=250+50", 300)],
            ],
            "RevTable": [
                ["Year", "直营", "代理"],
                ["2024", 900, 500],
                ["2025", 1100, 550],
            ],
            "Uncached": [
                ["k", "v"],
                ["new_fee_1", ("uncached_formula", "=100+200")],
            ],
        })
        csv_file = self.root / "extra.csv"
        csv_file.write_text("fact_id,value\nstaff_cut,-1200\n", encoding="utf-8")

        doc = self._base_doc(
            "refresh-e2e",
            [{
                "id": "p1", "kind": "layout", "layout_version": "0.1",
                "layout": {"id": "r", "type": "column", "padding": 48, "children": [
                    {"id": "ch1", "type": "leaf", "aspect_ratio": 2.2, "element": {
                        "type": "chart", "asset": "chart.stacked-column-bar",
                        "data": {"categories": ["2024"], "series": [{"name": "直营", "values": [800]}]},
                    }},
                ]},
            }],
            facts={
                "mgmt_start": {"value": 2000},
                "staff_start": {"value": 3000},
                "new_fee_1": {"value": 200},
                "staff_cut": {"value": -1000},
                "derived_sum": {"derived": {"op": "sum", "args": ["mgmt_start", "staff_start"]}},
            },
            data_links=[
                {"id": "l1", "kind": "fact_cell", "source": "budget.xlsx", "sheet": "CostBridge", "cell": "B4", "fact": "new_fee_1"},
                {"id": "l2", "kind": "fact_pairs", "source": "extra.csv", "range": "A2:B2"},
                {"id": "l3", "kind": "chart_table", "source": "budget.xlsx", "sheet": "RevTable", "range": "A1:C3",
                 "target": {"page_id": "p1", "block_id": "ch1"}},
            ],
        )
        v1_path = self.root / "author-v1.json"
        v2_path = self.root / "author-v2.json"
        v1_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

        res = _run_cli("refresh", "--input", str(v1_path), "--output", str(v2_path), cwd=self.root)
        self.assertEqual(res.returncode, 0, res.stderr)
        cli_out = json.loads(res.stdout)
        self.assertTrue(cli_out["valid"])
        receipt = cli_out["receipt"]
        self.assertEqual(receipt["schema"], REFRESH_SCHEMA)
        self.assertEqual(receipt["previous_revision"], 1)
        self.assertEqual(receipt["new_revision"], 2)
        self.assertEqual(receipt["changed_count"], 3)
        self.assertEqual(len(receipt["sources"]["budget.xlsx"]["sha256"]), 64)

        v2 = json.loads(v2_path.read_text(encoding="utf-8"))
        self.assertEqual(v2["facts"]["new_fee_1"]["value"], 300)
        self.assertEqual(v2["facts"]["staff_cut"]["value"], -1200)
        ch_data = v2["pages"][0]["layout"]["children"][0]["element"]["data"]
        self.assertEqual(ch_data["categories"], ["2024", "2025"])
        self.assertEqual(ch_data["series"][0]["values"], [900, 1100])

        # Idempotent re-refresh reports 0 changes
        _, receipt2 = refresh_document_links(v2, self.root)
        self.assertEqual(receipt2["changed_count"], 0)
        self.assertEqual(receipt2["unchanged_count"], 3)

        # Negative gate 1: uncached formula cell rejected
        bad_uncached = deepcopy(doc)
        bad_uncached["data_links"] = [{"kind": "fact_cell", "source": "budget.xlsx", "sheet": "Uncached", "cell": "B2", "fact": "new_fee_1"}]
        with self.assertRaisesRegex(DataLinkError, "no cached value"):
            refresh_document_links(bad_uncached, self.root)

        # Negative gate 2: missing sheet rejected
        bad_sheet = deepcopy(doc)
        bad_sheet["data_links"] = [{"kind": "fact_cell", "source": "budget.xlsx", "sheet": "NoSuchSheet", "cell": "B2", "fact": "new_fee_1"}]
        with self.assertRaisesRegex(DataLinkError, "not found"):
            refresh_document_links(bad_sheet, self.root)

        # Negative gate 3: derived fact overwrite rejected
        bad_derived = deepcopy(doc)
        bad_derived["data_links"] = [{"kind": "fact_cell", "source": "budget.xlsx", "sheet": "CostBridge", "cell": "B4", "fact": "derived_sum"}]
        with self.assertRaisesRegex(DataLinkError, "derived fact"):
            refresh_document_links(bad_derived, self.root)

        # Negative gate 4: CSV with named sheet rejected
        bad_csv_sheet = deepcopy(doc)
        bad_csv_sheet["data_links"] = [{"kind": "fact_pairs", "source": "extra.csv", "sheet": "Sheet1", "range": "A2:B2"}]
        with self.assertRaisesRegex(DataLinkError, "CSV files do not have named sheets"):
            refresh_document_links(bad_csv_sheet, self.root)

    # ------------------------------------------------------------------
    # 4. 9 New Flow, Gantt & Topology Parameterized Native-Editable Diagrams
    # ------------------------------------------------------------------
    def test_all_nine_new_diagrams_build_native_shapes_and_guard_inputs(self):
        new_blocks = [
            "process_flow", "swimlane_flow", "gantt_roadmap",
            "house_pillars", "architecture_frame", "tree_diagram",
            "decision_tree", "cycle_loop", "quadrant_matrix",
        ]
        pages = []
        for idx, bname in enumerate(new_blocks, 1):
            pages.append({
                "id": f"d{idx:02d}-{bname.replace('_', '-')}",
                "kind": "layout",
                "blocks": [
                    {"id": f"h{idx}", "block": "slide_header", "title": f"结构图示 {idx}：主论点清晰可复核"},
                    deepcopy(UI_BLOCKS[bname]["example"]),
                    {"id": f"f{idx}", "block": "source_footer", "text": "来源：合成演示样例。"},
                ],
            })
        # Also verify tree_diagram left_right direction
        lr_tree = deepcopy(UI_BLOCKS["tree_diagram"]["example"])
        lr_tree["id"] = "tree_lr"
        lr_tree["direction"] = "left_right"
        pages.append({
            "id": "d10-tree-lr",
            "kind": "layout",
            "blocks": [
                {"id": "h10", "block": "slide_header", "title": "横向拆解树验证"},
                lr_tree,
                {"id": "f10", "block": "source_footer", "text": "来源：合成演示样例。"},
            ],
        })

        doc = self._base_doc("nine-topologies", pages)
        budget = copy_budget(doc)
        self.assertEqual(budget["voice_flagged_pages"], [], f"unexpected voice flags: {budget}")
        self.assertEqual(budget["over_limit_pages"], [], f"unexpected copy over-limit: {budget}")

        out = self.root / "topo_built"
        receipt = build_project(doc, out, geometry_policy="computed")
        self.assertEqual(receipt["page_count"], 10)
        # Gantt slippage text "+16天" rendered cleanly
        gantt_svg = (out / "svg_output/03_d03-gantt-roadmap.svg").read_text(encoding="utf-8")
        self.assertIn("+16天", gantt_svg)
        self.assertIn("基准日", gantt_svg)

        self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
        pptx = self.root / "topo.pptx"
        exp = ppt_runtime.export_project(out, pptx, out / "tokens.json")
        self.assertEqual(exp["status"], "pass")
        self.assertEqual(exp["counts"]["slides"], 10)
        with ZipFile(pptx) as zf:
            for s_idx in range(1, 11):
                xml = ET.fromstring(zf.read(f"ppt/slides/slide{s_idx}.xml"))
                self.assertGreaterEqual(len(xml.findall(f".//{{{NS_P}}}grpSp")), 1, f"slide {s_idx} missing native grpSp")
                self.assertEqual(len(xml.findall(f".//{{{NS_P}}}pic")), 0, f"slide {s_idx} should not rasterize")

        # Negative gates for new diagrams
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "g_bad", "block": "gantt_roadmap", "start": "2026-06-01", "end": "2026-01-01",
                            "tasks": [{"id": "t1", "name": "任务", "start": "2026-02-01", "end": "2026-03-01"}]})
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "q_bad", "block": "quadrant_matrix",
                            "x_axis": {"label": "X"}, "y_axis": {"label": "Y"},
                            "items": [{"label": "越界点", "x": 120, "y": 50}]})
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "dt_bad", "block": "decision_tree",
                            "root": {"question": "缺否分支？", "yes": {"outcome": "通过"}}})
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "cy_bad", "block": "cycle_loop",
                            "center": {"title": "核心"}, "stages": [{"title": "一"}, {"title": "二"}]})

    # ------------------------------------------------------------------
    # 5. Template Asset Bridge (ui.template_design & discover --templates)
    # ------------------------------------------------------------------
    def test_template_design_bridge_and_discover_templates(self):
        res = _run_cli("discover", "--templates", cwd=self.root)
        self.assertEqual(res.returncode, 0, res.stderr)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["count"], 19)
        design_ids = {item["id"] for item in payload["template_designs"]}
        self.assertIn("design.parallel/columns-3", design_ids)
        res_all = _run_cli("discover", "--all-templates", cwd=self.root)
        self.assertEqual(res_all.returncode, 0, res_all.stderr)
        self.assertEqual(json.loads(res_all.stdout)["count"], 42)

        doc = self._base_doc("tpl-bridge-e2e", [{
            "id": "p1-tpl", "kind": "layout",
            "blocks": [
                {"id": "hdr", "block": "slide_header", "title": "通过资产桥直接复用精选页面模板"},
                deepcopy(UI_BLOCKS["template_design"]["example"]),
            ],
        }])
        out = self.root / "tpl_bridge_built"
        receipt = build_project(doc, out, geometry_policy="computed")
        self.assertEqual(receipt["asset_usage"]["ui_blocks"].get("ui.template_design"), 1)
        self.assertEqual(receipt["asset_usage"]["template_designs"].get("design.parallel/columns-3"), 1)
        self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
        exp = ppt_runtime.export_project(out, self.root / "tpl_bridge.pptx", out / "tokens.json")
        self.assertEqual(exp["status"], "pass")


if __name__ == "__main__":
    unittest.main()
