"""Regression tests for v0.52.6 Zero-Pathfinding Compiler & Introspection upgrades."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "skill-src" / "shared" / "scripts"
ENGINE = HTR_SCRIPTS / "report_engine.py"
BD_CLI = SHARED_SCRIPTS / "bd_cli.py"


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_inspect_inputs_profiles_xlsx_geojson_json(tmp_path: Path):
    import openpyxl

    inp = tmp_path / "inputs"
    inp.mkdir()

    # Merged banner on row 1, blank row 2, real headers on row 3
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rides"
    ws["A1"] = "2026 Shuttle Monthly Report"
    ws.append(["Department", "ShiftCode", "Rides"])
    ws.append(["PFA3A Assembly", "S1", 142])
    ws.append(["PFA3B Body", "S2", 33])
    ws.append(["PFA2A Assembly", "S1", 27])
    wb.save(inp / "rides.xlsx")

    (inp / "districts.geojson").write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"name": "Jiading"},
            "geometry": {"type": "Polygon", "coordinates": [[[121.1, 31.2], [121.3, 31.2], [121.3, 31.4], [121.1, 31.2]]]},
        }],
    }), encoding="utf-8")
    (inp / "meta.json").write_text(json.dumps({"budget_rmb": 27000, "vendor": "Techown"}), encoding="utf-8")

    r = _run([sys.executable, "-B", str(ENGINE), "inspect-inputs", str(inp)])
    assert r.returncode == 0, r.stderr + r.stdout
    data = json.loads(r.stdout)
    assert data["valid"] is True
    assert data["file_count"] == 3
    by_name = {f["file"]: f for f in data["files"]}
    rides = by_name["rides.xlsx"]["sheets"][0]
    assert rides["row_count"] == 3
    assert rides["header_row_1based"] == 2  # blank rows skipped by iter_rows filter
    num_col = next(c for c in rides["columns"] if c["name"] == "Rides")
    assert num_col["sum"] == 202.0
    assert by_name["districts.geojson"]["kind"] == "geojson"
    assert by_name["districts.geojson"]["bbox"] == [121.1, 31.2, 121.3, 31.4]
    assert "budget_rmb" in by_name["meta.json"]["top_keys"]


def test_bd_cli_schema_and_atomic_compile(tmp_path: Path):
    r_sc = _run([sys.executable, "-B", str(BD_CLI), "schema"])
    assert r_sc.returncode == 0, r_sc.stderr + r_sc.stdout
    sc = json.loads(r_sc.stdout)
    assert sc["valid"] is True
    assert "skeleton" in sc and sc["skeleton"]["schema"] == "htr.bd-brief.v1"

    brief = {
        "schema": "htr.bd-brief.v1",
        "project_id": "shuttle-zero-path",
        "mode": "report",
        "report_type": "decision",
        "topic": "2027 Shuttle O&M Budget",
        "audience": "Division CIA Management",
        "objective": "Approve ¥27,000 annual O&M budget for 2027",
        "economic_track": "none",
        "sources": [{"id": "src-1", "path": "inputs/rides.xlsx", "trust_tier": "L1", "verified_by_user": True, "note": "Official log"}],
        "core_contradiction": {
            "situation": "1-year free warranty ends Dec 2026 across 97 stops",
            "complication": "28 onboard bus terminals lose support from Jan 2027",
            "tension": "Deferring ¥27k risks shift disruption across 69 departments",
        },
        "known_facts": [{"id": "F1", "statement": "125,645 annual rides across 97 stops and 69 departments in 2026", "source_id": "src-1", "trust_tier": "L1"}],
        "contextual_deltas": [],
        "stakeholder_conflicts": [],
        "open_forks": [],
        "questions_for_user": [],
        "audience_objections": [{"id": "Q1", "question": "Is ¥27,000 competitive against peer quotes?", "severity": "blocking", "answered_by_page_id": "p2-ask"}],
        "proposed_pages": [
            {"id": "p1-scale", "role": "summary", "section": "main", "title": "System anchors 125.6k rides", "claim": "69 depts rely on 97 stops", "evidence_summary": "F1", "raises_question": "What does 2027 O&M cost?", "visual_hint": "chart.doughnut", "source": "src-1"},
            {"id": "p2-ask", "role": "decision", "section": "main", "title": "Approve ¥27k for 2027 O&M", "claim": "Lowest compliant quote", "evidence_summary": "F1", "answers_from_page_id": "p1-scale", "answers_objection_ids": ["Q1"], "visual_hint": "ui.decision_ask", "source": "src-1"},
        ],
    }
    bp = tmp_path / "bd-brief.json"
    sl = tmp_path / "storyline.json"
    md = tmp_path / "Report_Proposal.md"
    bp.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")

    r_cmp = _run([sys.executable, "-B", str(BD_CLI), "compile", "--input", str(bp), "--storyline", str(sl), "--plan-md", str(md)])
    assert r_cmp.returncode == 0, r_cmp.stderr + r_cmp.stdout
    out = json.loads(r_cmp.stdout)
    assert out["valid"] is True
    assert sl.is_file() and md.is_file()


def test_compact_12_item_schema_never_truncates():
    ids = "split,stack,chart.doughnut,chart.lollipop,chart.column-line,chart.bar,ui.interval_timeline,ui.evidence_table,ui.kpi_strip,ui.callout_banner,ui.decision_ask,ui.custom_svg"
    r = _run([sys.executable, "-B", str(ENGINE), "schema", ids])
    assert r.returncode == 0, r.stderr + r.stdout
    assert len(r.stdout) < 9500, f"12-item compact schema still too large: {len(r.stdout)} chars"
    data = json.loads(r.stdout)
    assert data["valid"] is True
    assert data["compact"] is True
    assert data["count"] == 12
    col_line = next(s for s in data["schemas"] if s["id"] == "chart.column-line")
    assert "show_line_values" in col_line["option_keys"]
    assert "y_label" in col_line["option_keys"]
    assert len(col_line["option_keys"]) >= 15


def test_geojson_svg_1shot_produces_valid_svg(tmp_path: Path):
    gj = tmp_path / "region.geojson"
    gj.write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"name": "District A"},
            "geometry": {
                "type": "MultiPolygon",
                "coordinates": [[[[121.0, 31.0], [121.5, 31.0], [121.5, 31.5], [121.0, 31.5], [121.0, 31.0]]]],
            },
        }],
    }), encoding="utf-8")
    pts = tmp_path / "pts.json"
    pts.write_text(json.dumps([
        {"lng": 121.15, "lat": 31.28, "emphasis": True, "label": "Anting Hub"},
        {"lng": 121.16, "lat": 31.27, "emphasis": True, "label": "Plant 2 Hub"},
        {"lng": 121.17, "lat": 31.26, "emphasis": True, "label": "Shiguang Rd"},
        {"lng": 121.18, "lat": 31.25, "emphasis": True, "label": "Aihui Rd"},
        {"lon": 121.35, "lat": 31.18, "r": 3.5},
    ]), encoding="utf-8")
    out_svg = tmp_path / "map.svg"
    r = _run([
        sys.executable, "-B", str(ENGINE), "geojson-svg",
        "--geojson", str(gj), "--points", str(pts), "--output", str(out_svg),
        "--title", "Shuttle Network", "--legend", "97 stops across Shanghai",
    ])
    assert r.returncode == 0, r.stderr + r.stdout
    res = json.loads(r.stdout)
    assert res["valid"] is True
    assert res["rings_drawn"] == 1
    assert res["points_drawn"] == 5
    assert res["points_skipped"] == 0
    assert res["check_svg"]["too_small_count"] == 0
    assert res["check_svg"]["clipped_count"] == 0
    assert res["check_svg"]["overlap_count"] == 0
    assert out_svg.is_file()


def test_check_svg_catches_inherited_small_font_and_clipping(tmp_path: Path):
    svg = tmp_path / "bad_map.svg"
    svg.write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 600'>"
        "<rect x='0' y='0' width='600' height='600' fill='#FFFFFF'/>"
        "<g font-size='12' fill='#333F48'>"
        "<text x='30' y='40'>Small Label One</text>"
        "<text x='30' y='44'>Small Label Two</text>"
        "<text x='575' y='300'>Clipped Right Edge Text</text>"
        "</g></svg>",
        encoding="utf-8",
    )
    r = _run([sys.executable, "-B", str(ENGINE), "check-svg", "--svg", str(svg), "--slot-width", "580", "--slot-height", "440"])
    assert r.returncode == 1
    data = json.loads(r.stdout)
    assert data["valid"] is False
    assert data["too_small_count"] == 3
    assert data["required_min_svg_font_px"] >= 16.0
    assert data["clipped_count"] >= 1
    assert data["overlap_count"] >= 1

    # Fix using the exact closed-form required_min_svg_font_px
    req = data["required_min_svg_font_px"]
    good = tmp_path / "good_map.svg"
    good.write_text(
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 600'>"
        f"<rect x='0' y='0' width='600' height='600' fill='#FFFFFF'/>"
        f"<g font-size='{req + 1}' fill='#333F48'>"
        f"<text x='30' y='60'>Anting Hub</text>"
        f"<text x='30' y='120'>97 stops</text>"
        f"</g></svg>",
        encoding="utf-8",
    )
    r2 = _run([sys.executable, "-B", str(ENGINE), "check-svg", "--svg", str(good), "--slot-width", "580", "--slot-height", "440"])
    assert r2.returncode == 0, r2.stderr + r2.stdout
    assert json.loads(r2.stdout)["valid"] is True


def test_canvas_svg_collect_all_small_texts_and_closed_form_measure(tmp_path: Path):
    svg = tmp_path / "tiny.svg"
    svg.write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 600'>"
        "<rect x='10' y='10' width='580' height='580' fill='#F8FAFC' stroke='#CBD5E1'/>"
        "<text x='40' y='80' font-size='10' fill='#111111'>Tiny One</text>"
        "<text x='40' y='140' font-size='11' fill='#111111'>Tiny Two</text>"
        "<text x='40' y='200' font-size='12' fill='#111111'>Tiny Three</text>"
        "</svg>",
        encoding="utf-8",
    )
    doc = {
        "schema_version": "0.1", "project_id": "svg-collect", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [], "facts": {},
        "pages": [{
            "id": "p1-svg", "kind": "layout", "intent": "analysis",
            "blocks": [
                {"id": "h1", "block": "slide_header", "kicker": "01", "title": "SVG collect-all check", "takeaway": "Reports all 3 small labels at once"},
                {"id": "m1", "block": "custom_svg", "svg_path": "tiny.svg", "height": 400},
            ],
        }],
    }
    ap = tmp_path / "author.json"
    ap.write_text(json.dumps(doc), encoding="utf-8")
    r = _run([sys.executable, "-B", str(ENGINE), "measure", "--compact", "--input", str(ap)])
    assert r.returncode == 1
    out = json.loads(r.stdout)
    err = out["errors_summary"][0]
    assert err["code"] == "canvas_svg_text_too_small"
    assert err["reason"] is not None and "font-size >=" in err["reason"]
    assert err["too_small_count"] == 3
    assert err["required_min_svg_font_px"] > 15.0
    assert len(err["offending_texts"]) == 3


def test_doughnut_multiword_english_legend_autowraps_and_atomic_build_overwrite_doctor(tmp_path: Path):
    doc = {
        "schema_version": "0.1", "project_id": "donut-autowrap", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [{"id": "s1", "path": "inputs/a.csv", "trust_tier": "L1"}], "facts": {},
        "pages": [{
            "id": "p1-donut", "kind": "layout", "intent": "analysis",
            "blocks": [
                {"id": "h1", "block": "slide_header", "kicker": "01", "title": "Top 6 departments account for 58.2% of riders", "takeaway": "Auto-wrapped legend fits cleanly inside a 52% left split"},
                {"id": "sp1", "block": "split", "ratios": [52, 48], "gap": 18, "items": [
                    {"id": "ch1", "block": "ft_chart", "asset": "chart.doughnut", "aspect_ratio": 1.35,
                     "data": {
                         "categories": [
                             "PFA3A Final Assembly", "PFA3A Staggered Shift", "PFA3B Body Shop",
                             "PFA2A Final Assembly", "PFEA3 Assembly 3", "PFMA MEB Assembly",
                             "Others (63 depts, e.g. PFA3P, PFSA2, MEB)",
                         ],
                         "series": [{"name": "Riders", "values": [142, 39, 33, 27, 23, 21, 205]}],
                     },
                     "options": {"title": "Active Riders by Department", "center_label": "490\nRiders", "label_content": "both"}},
                    {"id": "cb1", "block": "callout_banner", "label": "Coverage", "text": "97 stops span 69 departments across regular and staggered shifts."},
                ]},
                {"id": "f1", "block": "source_footer", "text": "Source: Shuttle Station & Ride Logs (2026)."},
            ],
        }],
    }
    ap = tmp_path / "author.json"
    ap.write_text(json.dumps(doc), encoding="utf-8")
    built = tmp_path / "built"
    pptx = tmp_path / "out.pptx"

    # First build
    r1 = _run([sys.executable, "-B", str(ENGINE), "build", "--for-audience", "--geometry-policy", "computed",
               "--input", str(ap), "--output", str(built), "--pptx", str(pptx), "--doctor"])
    assert r1.returncode == 0, r1.stderr + r1.stdout
    out1 = json.loads(r1.stdout)
    assert pptx.is_file()
    assert "doctor" in out1 and out1["doctor"]["status"] in {"pass", "warn", "blocked"}

    # Second build WITHOUT --overwrite must fail cleanly
    r_fail = _run([sys.executable, "-B", str(ENGINE), "build", "--for-audience", "--geometry-policy", "computed",
                   "--input", str(ap), "--output", str(built), "--pptx", str(pptx)])
    assert r_fail.returncode != 0

    # Third build WITH --overwrite --doctor succeeds atomically
    r2 = _run([sys.executable, "-B", str(ENGINE), "build", "--overwrite", "--for-audience", "--geometry-policy", "computed",
               "--input", str(ap), "--output", str(built), "--pptx", str(pptx), "--doctor"])
    assert r2.returncode == 0, r2.stderr + r2.stdout
    out2 = json.loads(r2.stdout)
    assert out2["pptx"] == str(pptx.resolve())
    assert "doctor" in out2


def test_closed_form_table_weight_and_maxlength_hints(tmp_path: Path):
    # 1) When sum(lows) <= available, skewed column_weights water-fill cleanly without crashing!
    doc = {
        "schema_version": "0.1", "project_id": "tbl-waterfill", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [], "facts": {},
        "pages": [{
            "id": "p1-tbl", "kind": "layout", "intent": "analysis",
            "blocks": [
                {"id": "h1", "block": "slide_header", "kicker": "01", "title": "Table weight waterfill", "takeaway": "Auto-solves skewed column_weights when total fits"},
                {"id": "t1", "block": "evidence_table",
                 "columns": ["SAP", "Supplier Full Legal Name", "Annual Price"],
                 "column_weights": [85, 8, 7],
                 "rows": [["29227", "Shanghai Techown Information Technology Co.", "¥27,000"]]},
            ],
        }],
    }
    ap = tmp_path / "author.json"
    ap.write_text(json.dumps(doc), encoding="utf-8")
    r = _run([sys.executable, "-B", str(ENGINE), "measure", "--compact", "--input", str(ap)])
    assert r.returncode == 0, r.stderr + r.stdout
    assert json.loads(r.stdout)["valid"] is True

    # 2) Also test report_ppt.py exact char length on cover topic maxLength
    doc2 = {
        "schema_version": "0.1", "project_id": "cover-maxlen", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [], "facts": {},
        "pages": [{
            "id": "p0-cover", "kind": "layout", "intent": "cover", "page_role": "cover",
            "blocks": [{
                "id": "c1", "block": "template_design", "design": "design.cover/split",
                "content": {
                    "eyebrow": "Division CIA",
                    "hero_title": "Shuttle Bus O&M",
                    "topic": "This intentionally overly long subtitle topic exceeds the sixty character cover template schema limit by quite a lot",
                    "author": "CIA", "date": "2026-12",
                },
            }],
        }],
    }
    ap2 = tmp_path / "author2.json"
    ap2.write_text(json.dumps(doc2), encoding="utf-8")
    r2 = _run([sys.executable, "-B", str(ENGINE), "measure", "--compact", "--input", str(ap2)])
    assert r2.returncode == 1
    out2 = json.loads(r2.stdout)
    reason2 = out2["errors_summary"][0]["reason"] or ""
    assert "chars > maxLength" in reason2


def test_v0527_defensive_visual_defaults_doughnut_lollipop_and_geojson(tmp_path: Path):
    # 1) Doughnut single-line center_label auto-splits into 2 balanced lines inside the inner hole,
    #    and Lollipop with favorable_direction='lower' auto-shows values & highlights lowest in focus color.
    doc = {
        "schema_version": "0.1", "project_id": "v0527-visual", "revision": 1,
        "brief": {"audience": "Exec", "language": "en-US", "palette_id": "classic", "design_profile": "report-14pt"},
        "sources": [], "facts": {},
        "pages": [{
            "id": "p1-vis", "kind": "layout", "intent": "comparison",
            "blocks": [
                {"id": "h1", "block": "slide_header", "kicker": "01", "title": "Defensive visual defaults", "takeaway": "Auto-wrap doughnut center + auto-highlight favorable lollipop"},
                {"id": "sp1", "block": "split", "ratios": [50, 50], "gap": 18, "items": [
                    {"id": "d1", "block": "ft_chart", "asset": "chart.doughnut", "aspect_ratio": 1.4,
                     "data": {"categories": ["Plant 3", "Plant 2", "Others"], "series": [{"name": "Rides", "values": [60, 20, 20]}]},
                     "options": {"center_label": "10,865 ride records", "label_content": "percent"}},
                    {"id": "l1", "block": "ft_chart", "asset": "chart.lollipop", "aspect_ratio": 1.4,
                     "data": {"categories": ["Techown 29227", "Fanyou 82757", "Yonyou 25784"], "series": [{"name": "Quote", "values": [27000, 55000, 70000]}]},
                     "options": {"favorable_direction": "lower", "number_format": "comma", "highlight_categories": ["Techown (SAP 29227)"]}},
                ]},
            ],
        }],
    }
    ap = tmp_path / "author.json"
    built = tmp_path / "built"
    ap.write_text(json.dumps(doc), encoding="utf-8")
    r = _run([sys.executable, "-B", str(ENGINE), "build", "--overwrite", "--for-audience", "--geometry-policy", "computed", "--input", str(ap), "--output", str(built)])
    assert r.returncode == 0, r.stderr + r.stdout
    svg = sorted((built / "svg_output").glob("*.svg"))[0].read_text(encoding="utf-8")
    # Doughnut center_label split into separate <text> nodes
    assert ">10,865</text>" in svg
    assert ">ride records</text>" in svg
    # Lollipop auto-showed comma-formatted values & muted peer circles in #C8D0D8 while focusing lowest
    assert ">27,000</text>" in svg
    assert ">55,000</text>" in svg
    assert ">70,000</text>" in svg
    assert "#C8D0D8" in svg

    # 2) geojson-svg auto-scales bubble radius from `value` and auto-emphasizes dominant hub (>=3x median)
    gj = tmp_path / "g.geojson"
    gj.write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"name": "D1"},
            "geometry": {"type": "Polygon", "coordinates": [[[121.0, 31.0], [121.6, 31.0], [121.6, 31.6], [121.0, 31.6], [121.0, 31.0]]]},
        }],
    }), encoding="utf-8")
    pts = tmp_path / "p.json"
    pts.write_text(json.dumps([
        {"code": "Z003", "lng": 121.2, "lat": 31.3, "value": 92115},
        {"code": "A001", "lng": 121.3, "lat": 31.2, "value": 1200},
        {"code": "A002", "lng": 121.4, "lat": 31.4, "value": 800},
        {"code": "A003", "lng": 121.5, "lat": 31.1, "value": 400},
    ]), encoding="utf-8")
    msvg = tmp_path / "map_val.svg"
    rg = _run([sys.executable, "-B", str(ENGINE), "geojson-svg", "--geojson", str(gj), "--points", str(pts), "--output", str(msvg)])
    assert rg.returncode == 0, rg.stderr + rg.stdout
    mtxt = msvg.read_text(encoding="utf-8")
    assert 'opacity="0.16"' in mtxt  # Dominant hub halo emitted automatically
    assert "Z003 (92,115)" in mtxt
    assert 'r="10.5"' in mtxt  # Largest bubble scaled up from value

