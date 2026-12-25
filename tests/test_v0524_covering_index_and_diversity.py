"""Regression tests for v0.52.4 O(1) Covering Index, Self-Healing Errors, decision_ask EN i18n, and Anti-Path-Dependency gates."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
ENGINE = SCRIPTS / "report_engine.py"


def _add_scripts():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))


def test_batch_schema_o1_and_aliases():
    r = subprocess.run(
        [sys.executable, "-B", str(ENGINE), "schema", "split,ui.stack,chart.donut,chart.heatmap,chart.lollipop,ui.interval_timeline,ui.house_pillars,ui.decision_ask"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    assert len(r.stdout) < 11000, f"batch schema output too bloated: {len(r.stdout)} chars"
    data = json.loads(r.stdout)
    assert data["valid"] is True
    assert data["count"] == 8
    ids = [s["id"] for s in data["schemas"]]
    assert "ui.split" in ids
    assert "ui.stack" in ids
    assert "chart.doughnut" in ids
    assert "chart.xy-heatmap" in ids
    assert "chart.lollipop" in ids
    assert "ui.interval_timeline" in ids
    assert "ui.house_pillars" in ids
    assert "ui.decision_ask" in ids


def test_icon_alias_and_did_you_mean():
    _add_scripts()
    from presentation_icons import resolve_icon_key
    from report_ppt import TemplateInputError

    key, _, _ = resolve_icon_key("activity", strict=True)
    assert key == "trend-up"

    try:
        resolve_icon_key("zzzz-qqqq-xxxx", strict=True)
        assert False, "expected TemplateInputError"
    except TemplateInputError as exc:
        assert "did_you_mean=" in str(exc)


def test_chart_alias_and_did_you_mean():
    _add_scripts()
    from presentation_chart_assets import describe_chart_asset
    from report_ppt import TemplateInputError

    rec = describe_chart_asset("chart.donut")
    assert rec["id"] == "chart.doughnut"
    rec2 = describe_chart_asset("chart.stacked-column")
    assert rec2["id"] == "chart.stacked-column-bar"

    try:
        describe_chart_asset("chart.super-bogus-xyz")
        assert False, "expected TemplateInputError"
    except TemplateInputError as exc:
        assert "did_you_mean=" in str(exc)


def test_decision_ask_english_localization():
    _add_scripts()
    from presentation_ui_topologies import decision_ask_svg

    colors = {
        "ink": "#111111", "dark": "#333F48", "muted": "#666666", "white": "#FFFFFF",
        "surface": "#F2F4F7", "rule": "#CBD5E1", "accent": "#0077C8",
        "risk": "#CB333B", "risk_soft": "#FDECEC",
    }
    spec = {
        "_language": "en-US",
        "canvas_width": 860,
        "decisions": [{
            "priority": "P0",
            "topic": "Approve ¥27,000 2027 Shuttle O&M Budget",
            "options": ["A: Approve ¥27k C-Parts budget", "B: Defer to next cycle"],
            "recommendation": "Approve Option A under Division CIA",
            "resource": "¥27,000 excl. tax",
            "impact": "No vendor coverage for 28 bus terminals from Jan 2027",
            "owner": "Controlling / CIA",
            "deadline": "Before 2027",
        }],
        "supports": [{
            "blocker": "Post-approval PO documentation",
            "ask": "Attach stamped quotes and aligned Shuttle O&M task book",
            "owner": "Procurement",
            "deadline": "Post-approval",
        }],
    }
    svg_markup, _, _ = decision_ask_svg(spec, colors)
    for zh_leak in ("拍板方", "不决后果", "阻塞影响", "资源需求", "需协助", "配套协调支持", "首要拍板"):
        assert zh_leak not in svg_markup, f"Chinese chrome leaked in EN decision_ask: {zh_leak}"
    assert "Approver: Controlling / CIA" in svg_markup
    assert "Risk if Deferred" in svg_markup
    assert "Recommend:" in svg_markup


def test_measure_compact_and_overflow_child_heights(tmp_path):
    doc = {
        "schema_version": "0.1", "project_id": "ov-test", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [], "facts": {},
        "pages": [{
            "id": "p1-ov", "kind": "layout", "intent": "analysis",
            "blocks": [
                {"id": "p1-hdr", "block": "slide_header", "kicker": "01", "title": "Overflow test slide", "takeaway": "Verifies per-block heights"},
                {"id": "p1-ch1", "block": "ft_chart", "asset": "chart.column", "height": 340,
                 "data": {"categories": ["A", "B"], "series": [{"name": "S", "values": [10, 20]}]}, "options": {"title": "Tall Chart 1"}},
                {"id": "p1-ch2", "block": "ft_chart", "asset": "chart.column", "height": 340,
                 "data": {"categories": ["A", "B"], "series": [{"name": "S", "values": [10, 20]}]}, "options": {"title": "Tall Chart 2"}},
            ],
        }],
    }
    ap = tmp_path / "author.json"
    ap.write_text(json.dumps(doc), encoding="utf-8")
    r = subprocess.run([sys.executable, "-B", str(ENGINE), "measure", "--compact", "--input", str(ap)], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    assert r.returncode == 1
    out = json.loads(r.stdout)
    assert out["compact"] is True
    assert len(r.stdout) < 4000
    err = out["errors_summary"][0]
    assert err["code"] == "layout_overflow"
    assert isinstance(err.get("child_heights_px"), dict) and len(err["child_heights_px"]) >= 2
    assert "Tallest block:" in err.get("recovery_hint", "")


def test_doctor_anti_path_dependency_gates(tmp_path):
    doc = {
        "schema_version": "0.1", "project_id": "mono-test", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [], "facts": {},
        "pages": [
            {
                "id": "p1-share", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "kicker": "01", "title": "Three plants hold 80.2% of riders", "takeaway": "Major share"},
                    {"id": "k1", "block": "kpi_strip", "items": [{"label": "A", "value": "10"}, {"label": "B", "value": "20"}]},
                    {"id": "s1", "block": "split", "ratios": [60, 40], "items": [
                        {"id": "c1", "block": "ft_chart", "asset": "chart.bar", "aspect_ratio": 1.8,
                         "data": {"categories": ["P3", "P2", "MEB", "Other"], "series": [{"name": "R", "values": [301, 49, 43, 97]}]}, "options": {"title": "Riders"}},
                        {"id": "b1", "block": "callout_banner", "label": "Note", "text": "Summary"},
                    ]},
                ],
            },
            {
                "id": "p2-repeat", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h2", "block": "slide_header", "kicker": "02", "title": "Second slide repeats skeleton", "takeaway": "Same layout"},
                    {"id": "k2", "block": "kpi_strip", "items": [{"label": "C", "value": "30"}, {"label": "D", "value": "40"}]},
                    {"id": "s2", "block": "split", "ratios": [60, 40], "items": [
                        {"id": "c2", "block": "ft_chart", "asset": "chart.column", "aspect_ratio": 1.8,
                         "data": {"categories": ["X", "Y"], "series": [{"name": "V", "values": [5, 10]}]}, "options": {"title": "Vals"}},
                        {"id": "b2", "block": "callout_banner", "label": "Note", "text": "Summary"},
                    ]},
                ],
            },
        ],
    }
    ap = tmp_path / "author.json"
    ap.write_text(json.dumps(doc), encoding="utf-8")
    r = subprocess.run([sys.executable, "-B", str(ENGINE), "doctor", "--author", str(ap), "--no-preflight"], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    out = json.loads(r.stdout)
    codes = {w["code"] for w in out.get("warnings", [])}
    assert "DOC_DECK_SKELETON_REPETITION" in codes
    assert "DOC_BAR_PATH_DEPENDENCY" in codes


def test_skill_md_v0524_rules_and_limits():
    bd = (ROOT / "business-discovery" / "SKILL.md").read_text(encoding="utf-8")
    htr = (ROOT / "skill-src" / "how-to-report" / "SKILL.md").read_text(encoding="utf-8")
    aud = (ROOT / "skill-src" / "report-audit" / "SKILL.md").read_text(encoding="utf-8")
    suite = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    # 6-Axis First-Principles BD (zero case-hardcoded Shuttle Bus strings)
    assert "bd-first-principles-axes.md" in bd
    assert "认识独立性与利益隔离" in bd and "争点序位与因果时序" in bd and "共同语境与梯度修复" in bd
    assert "错时生产" not in bd and "西上海S" not in bd and "立项会 vs 采购会" not in bd
    # Phase-0 BD default-on gate + 5-Axis Diagram Semiotics
    assert "bd_cli.py" in suite and "bd-first-principles-axes.md" in suite
    assert "bd-first-principles-axes.md" in htr and "diagram-semiotics-and-weight.md" in htr
    assert "DOC_BD_INTAKE_BYPASSED" in htr and "schema" in htr and "measure --compact" in htr and "Top 6" in htr
    assert "bd-first-principles-axes.md" in aud and "diagram-semiotics-and-weight.md" in aud
    assert "认识独立性红线" in aud and "Top 6" in aud and "受众颗粒度越界" in aud
    assert len(aud) <= 5500, f"report-audit/SKILL.md too long: {len(aud)} chars"


def test_visual_router_prevents_house_pillars_on_operational_checklist():
    _add_scripts()
    from presentation_visual_router import route_visual

    res = route_visual("2027年甲方四项常规运维职责清单与交付范围明细对照")
    prim = res["primary_recommendation"]["target"]
    assert prim != "ui.house_pillars", f"house_pillars should NOT win for an operational checklist, got {prim}"
    assert prim in {"ui.evidence_table", "ui.business_capability_map", "ui.card_grid"}, f"unexpected primary: {prim}"


def test_doctor_bd_intake_gate_and_heavy_diagram_stacking(tmp_path):
    src = tmp_path / "inputs"
    src.mkdir()
    (src / "data.csv").write_text("dept,rides\nA,100\n", encoding="utf-8")
    doc = {
        "schema_version": "0.1", "project_id": "gate-test", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [{"id": "s1", "path": "inputs/data.csv", "trust_tier": "L1"}], "facts": {},
        "pages": [
            {"id": "p0", "kind": "layout", "intent": "cover", "page_role": "cover", "blocks": [
                {"id": "h0", "block": "slide_header", "title": "Cover", "takeaway": "Sub"},
            ]},
            {"id": "p1", "kind": "layout", "intent": "analysis", "blocks": [
                {"id": "h1", "block": "slide_header", "title": "Heavy stacked slide", "takeaway": "Obesity test"},
                {"id": "top-box", "block": "custom_svg", "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 80'><rect width='600' height='80'/></svg>"},
                {"id": "hp1", "block": "house_pillars",
                 "roof": {"title": "Scope"}, "pillars": [{"title": "P1", "items": ["A"]}, {"title": "P2", "items": ["B"]}],
                 "foundation": {"title": "Base", "items": ["X"]}},
            ]},
            {"id": "p2", "kind": "layout", "intent": "analysis", "blocks": [
                {"id": "h2", "block": "slide_header", "title": "Third slide", "takeaway": "Summary"},
            ]},
        ],
    }
    ap = tmp_path / "author.json"
    ap.write_text(json.dumps(doc), encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-B", str(ENGINE), "doctor", "--work-dir", str(tmp_path), "--author", str(ap), "--sources", str(src), "--no-preflight"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True,
    )
    codes = {w["code"] for w in json.loads(r.stdout).get("warnings", [])}
    assert "DOC_BD_INTAKE_BYPASSED" in codes
    assert "DOC_HEAVY_DIAGRAM_STACKING" in codes

    # Adding bd-brief.json clears DOC_BD_INTAKE_BYPASSED
    (tmp_path / "bd-brief.json").write_text("{}", encoding="utf-8")
    r2 = subprocess.run(
        [sys.executable, "-B", str(ENGINE), "doctor", "--work-dir", str(tmp_path), "--author", str(ap), "--sources", str(src), "--no-preflight"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True,
    )
    codes2 = {w["code"] for w in json.loads(r2.stdout).get("warnings", [])}
    assert "DOC_BD_INTAKE_BYPASSED" not in codes2


def test_doughnut_top6_others_renders_neutral_grey(tmp_path):
    doc = {
        "schema_version": "0.1", "project_id": "donut-test", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [], "facts": {},
        "pages": [{
            "id": "p1-donut", "kind": "layout", "intent": "analysis",
            "blocks": [
                {"id": "h1", "block": "slide_header", "kicker": "01", "title": "Top 6 departments represent 58.2% of riders", "takeaway": "490 unique riders"},
                {"id": "d1", "block": "ft_chart", "asset": "chart.doughnut", "aspect_ratio": 2.6,
                 "data": {
                     "categories": [
                         "PFA3A Assembly", "PFA3A (Staggered)", "PFA3B Body", "PFA2A Assembly",
                         "PFEA3 Assembly 3", "PFMA MEB Assembly",
                         "Others (63 depts, e.g. PFA3P, PFSA2, MEB)",
                     ],
                     "series": [{"name": "Riders", "values": [142, 39, 33, 27, 23, 21, 205]}],
                 },
                 "options": {"title": "Active Riders by Dept (Nov, n=490)", "center_label": "490\nRiders", "label_content": "both"}},
            ],
        }],
    }
    ap = tmp_path / "author.json"
    out_dir = tmp_path / "built"
    ap.write_text(json.dumps(doc), encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-B", str(ENGINE), "build", "--for-audience", "--geometry-policy", "computed",
         "--input", str(ap), "--output", str(out_dir)],
        stdin=subprocess.DEVNULL, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    svg_files = sorted((out_dir / "svg_output").glob("*.svg"))
    assert svg_files, "expected built SVG output"
    svg = svg_files[0].read_text(encoding="utf-8")
    assert "#CBD5E1" in svg, "Expected Others slice/swatch to render in neutral grey #CBD5E1"
    assert "(63 depts, e.g. PFA3P, PFSA2, MEB)" in svg


def test_doctor_enterprise_closing_slide_order(tmp_path):
    base_doc = {
        "schema_version": "0.1", "project_id": "tp-order-test", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "theme_pack": "svw-16x9", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [], "facts": {},
        "pages": [
            {"id": "p0", "kind": "layout", "intent": "cover", "page_role": "cover", "blocks": [
                {"id": "h0", "block": "slide_header", "title": "Cover", "takeaway": "Sub"},
            ]},
            {"id": "p1", "kind": "layout", "intent": "analysis", "blocks": [
                {"id": "h1", "block": "slide_header", "title": "Main slide", "takeaway": "Key point"},
            ]},
            {"id": "b1", "kind": "layout", "intent": "appendix", "section": "backup", "page_role": "backup", "blocks": [
                {"id": "hb1", "block": "slide_header", "title": "Backup slide", "takeaway": "Data"},
            ]},
        ],
    }
    ap1 = tmp_path / "missing_closing.json"
    ap1.write_text(json.dumps(base_doc), encoding="utf-8")
    r1 = subprocess.run([sys.executable, "-B", str(ENGINE), "doctor", "--author", str(ap1), "--no-preflight"], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    codes1 = {w["code"] for w in json.loads(r1.stdout).get("warnings", [])}
    assert "DOC_ENTERPRISE_CLOSING_SLIDE_ORDER" in codes1

    # Insert closing between Main and Backup -> warning clears
    ok_doc = json.loads(json.dumps(base_doc))
    ok_doc["pages"].insert(2, {
        "id": "p-closing", "kind": "layout", "intent": "section", "page_role": "closing", "section": "main",
        "blocks": [{"id": "ftc", "block": "source_footer", "text": " "}],
    })
    ap2 = tmp_path / "ok_closing.json"
    ap2.write_text(json.dumps(ok_doc), encoding="utf-8")
    r2 = subprocess.run([sys.executable, "-B", str(ENGINE), "doctor", "--author", str(ap2), "--no-preflight"], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    codes2 = {w["code"] for w in json.loads(r2.stdout).get("warnings", [])}
    assert "DOC_ENTERPRISE_CLOSING_SLIDE_ORDER" not in codes2
