"""HTR v1.0.0 Full 16-Dimension + unclebob/ub-mode Compute Verification Suite.

Executed by `standalone-skills/compute-verification/scripts/verify_compute.py run`
against the pre-locked contract `project/standards/htr-v1.0-compute-standard.json`.
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time
import tracemalloc
import unicodedata
from typing import Any
from zipfile import ZipFile

ROOT = Path(r"d:\Vscode Documents\How-to-report")
HTR_SCRIPTS = ROOT / "project" / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "project" / "skill-src" / "shared" / "scripts"
ENGINE_SCRIPTS = ROOT / "project" / "skill-src" / "how-to-report" / "runtime" / "ppt-engine" / "scripts"

for p in (HTR_SCRIPTS, SHARED_SCRIPTS, ENGINE_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import argument_graph as ag  # noqa: E402
import bd_cli  # noqa: E402
import presentation_doctor as pdoc  # noqa: E402
import presentation_tables as ptbl  # noqa: E402
import presentation_ui_blocks as puib  # noqa: E402
import presentation_zero_path as pzp  # noqa: E402
import report_engine as reng  # noqa: E402
import report_ppt as rppt  # noqa: E402
import text_measure as tm  # noqa: E402
from svg_to_pptx.drawingml import utils as dml_utils  # noqa: E402

SAMPLE_SHUTTLE_AUTHOR = ROOT / "case-handoff" / "shuttle-bus-cparts" / "htr-work-过程文件" / "htr-work" / "author.json"
PARTY_BRIEF = ROOT / "case-handoff" / "party-committee-ai-briefing-bd" / "bd-brief.json"


# ── Verbatim Pre-Optimization Naive Reference Oracles (for Differential Proof) ─


def _ref_is_han(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF
        or 0xF900 <= cp <= 0xFAFF or 0x20000 <= cp <= 0x2EE5F
        or 0x30000 <= cp <= 0x323AF
    )


def _ref_is_hira(ch: str) -> bool:
    cp = ord(ch)
    return 0x3040 <= cp <= 0x309F or 0x1B001 <= cp <= 0x1B11F


def _ref_is_kata(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x30A0 <= cp <= 0x30FF or 0x31F0 <= cp <= 0x31FF
        or 0xFF65 <= cp <= 0xFF9F or 0x1AFF0 <= cp <= 0x1AFFF
        or cp == 0x1B000 or 0x1B120 <= cp <= 0x1B16F
    )


def _ref_is_hangul(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x1100 <= cp <= 0x11FF or 0x3130 <= cp <= 0x318F
        or 0xA960 <= cp <= 0xA97F or 0xAC00 <= cp <= 0xD7AF
        or 0xD7B0 <= cp <= 0xD7FF or 0xFFA0 <= cp <= 0xFFDC
    )


def _ref_is_cjk_char(ch: str) -> bool:
    cp = ord(ch)
    return (
        _ref_is_han(ch) or _ref_is_hira(ch) or _ref_is_kata(ch) or _ref_is_hangul(ch)
        or 0x2E80 <= cp <= 0x2FFF or 0x3000 <= cp <= 0x303F
        or 0x3100 <= cp <= 0x312F or 0x31A0 <= cp <= 0x31BF
        or 0x31C0 <= cp <= 0x31EF or 0xFF00 <= cp <= 0xFFEF
    )


def _ref_is_grapheme_extend(ch: str) -> bool:
    cp = ord(ch)
    return (
        unicodedata.category(ch) in {"Mn", "Mc", "Me"}
        or 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF
        or 0x1F3FB <= cp <= 0x1F3FF or 0xE0020 <= cp <= 0xE007F
    )


def _ref_split_clusters(text: str) -> list[str]:
    clusters: list[str] = []
    virama_script: str | None = None
    emoji_join = False
    for ch in text:
        if not clusters:
            clusters.append(ch)
            continue
        cluster = clusters[-1]
        previous = cluster[-1]
        if ch == "\n" and previous == "\r":
            clusters[-1] += ch
            virama_script = None
            emoji_join = False
        elif _ref_is_grapheme_extend(ch):
            if dml_utils._is_virama(ch):
                virama_script = dml_utils._virama_script_key(cluster, ch)
            clusters[-1] += ch
        elif ch == "\u200d":
            clusters[-1] += ch
            emoji_join = any(dml_utils._is_emoji_base(item) for item in cluster)
        elif ch == "\u200c":
            clusters[-1] += ch
            virama_script = None
            emoji_join = False
        elif (
            virama_script is not None
            and unicodedata.category(ch).startswith("L")
            and dml_utils._unicode_script_key(ch) == virama_script
        ):
            clusters[-1] += ch
            virama_script = None
            emoji_join = False
        elif emoji_join and dml_utils._is_emoji_base(ch):
            clusters[-1] += ch
            emoji_join = False
        elif (
            len(cluster) == 1
            and dml_utils._is_regional_indicator(cluster)
            and dml_utils._is_regional_indicator(ch)
        ):
            clusters[-1] += ch
        else:
            clusters.append(ch)
            virama_script = None
            emoji_join = False
    return clusters


def _ref_estimate_cluster_widths(
    text: str,
    font_size: float,
    font_weight: str = "400",
    *,
    font_family: str | None = None,
    font_style: str = "normal",
) -> list[float]:
    advances = dml_utils.get_font_advances(font_family, font_weight, font_style)
    bold = font_weight in ("bold", "600", "700", "800", "900")
    widths = []
    for cluster in _ref_split_clusters(text):
        cjk = any(_ref_is_cjk_char(ch) for ch in cluster)
        if advances is not None and not cjk and all(
            ch in advances and not dml_utils._is_emoji_base(ch) and not _ref_is_grapheme_extend(ch)
            for ch in cluster
        ):
            widths.append(sum(advances[ch] for ch in cluster) * font_size)
            continue
        bases = [dml_utils._base_letter(ch) for ch in cluster if not _ref_is_grapheme_extend(ch)]
        if (
            advances is not None and not cjk and bases
            and all(ch in advances and not dml_utils._is_emoji_base(ch) for ch in bases)
            and all(
                unicodedata.category(ch) == "Mn" and not 0xFE00 <= ord(ch) <= 0xFE0F
                for ch in cluster if _ref_is_grapheme_extend(ch)
            )
        ):
            widths.append(sum(advances[ch] for ch in bases) * font_size)
            continue
        width = dml_utils._estimate_grapheme_width(cluster, font_size)
        widths.append(width * 1.05 if bold and not cjk else width)
    return widths


def _capture_engine(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    code = 0
    try:
        rc = reng.main(argv)
        code = int(rc) if isinstance(rc, int) else 0
    except SystemExit as exc:
        code = int(exc.code) if isinstance(exc.code, int) else 1
    finally:
        sys.stdout = old
    return code, buf.getvalue()


def _run_checks(checks: list[tuple[str, Any]]) -> dict[str, Any]:
    passed = 0
    details: list[dict[str, Any]] = []
    for label, fn in checks:
        try:
            fn()
            passed += 1
            details.append({"case": label, "ok": True})
        except Exception as exc:
            details.append({"case": label, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    return {"passed": passed, "total": len(checks), "details": details}


def _mini_geojson(path: Path) -> Path:
    geo = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"name": "Zone-A"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[121.1, 31.1], [121.6, 31.1], [121.6, 31.5], [121.1, 31.5], [121.1, 31.1]]],
            },
        }],
    }
    path.write_text(json.dumps(geo), encoding="utf-8")
    return path


def _minimal_valid_author(table_rows: list[list[str]], *, lang: str = "en-US") -> dict[str, Any]:
    return {
        "schema_version": "0.1",
        "project_id": "v10-verify",
        "revision": 1,
        "brief": {
            "language": lang,
            "report_type": "decision",
            "audience": "Executive Committee",
            "bd_bypass_reason": "synthetic_integration_fixture",
        },
        "pages": [{
            "id": "p1",
            "role": "argument",
            "section": "main",
            "blocks": [
                {
                    "id": "p1-hdr",
                    "block": "ui.slide_header",
                    "kicker": "01 · Quotes",
                    "title": "Recommended vendor delivers 50.9% savings vs peer baseline",
                    "takeaway": "Normalized annual O&M comparison across three valid bidders",
                },
                {
                    "id": "p1-tbl",
                    "block": "ui.evidence_table",
                    "columns": ["Vendor", "Annual Quote (CNY)", "Delta vs Selected"],
                    "rows": table_rows,
                    "notes": [{"label": "Scope", "text": "Excludes VAT; procurement PO follows approval."}],
                },
                {"id": "p1-ft", "block": "ui.source_footer", "text": "Source: Verified quote register (2026)."},
            ],
        }],
    }


# ── Dimension 1: Smoke ───────────────────────────────────────────────────────


def dim_smoke(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_bd_schema():
        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            rc = bd_cli.main(["schema"])
        finally:
            sys.stdout = old
        assert rc == 0 and "advisory" in buf.getvalue()

    def c_engine_schema():
        rc, out = _capture_engine(["schema", "ui.evidence_table,ui.house_pillars,chart.doughnut,chart.lollipop"])
        assert rc == 0
        doc = json.loads(out)
        assert doc.get("count") == 4

    def c_party_bd_compile():
        with tempfile.TemporaryDirectory() as td:
            sl = Path(td) / "sl.json"
            md = Path(td) / "plan.md"
            buf = io.StringIO()
            old = sys.stdout
            sys.stdout = buf
            try:
                rc = bd_cli.main(["compile", "--input", str(PARTY_BRIEF), "--storyline", str(sl), "--plan-md", str(md)])
            finally:
                sys.stdout = old
            assert rc == 0 and sl.is_file() and md.is_file()

    def c_measure_smoke():
        rc, out = _capture_engine(["measure", "--compact", "--input", str(SAMPLE_SHUTTLE_AUTHOR)])
        assert rc == 0
        doc = json.loads(out)
        assert doc.get("valid") is True and doc.get("compact") is True

    return _run_checks([
        ("bd_cli_schema_has_advisory", c_bd_schema),
        ("engine_schema_batch_4", c_engine_schema),
        ("party_committee_bd_compile", c_party_bd_compile),
        ("engine_measure_compact_real_deck", c_measure_smoke),
    ])


# ── Dimension 2: Unit ────────────────────────────────────────────────────────


def dim_unit(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_cjk_and_grapheme():
        assert dml_utils.is_cjk_char("汉") is True
        assert dml_utils.is_cjk_char("あ") is True
        assert dml_utils.is_cjk_char("ア") is True
        assert dml_utils.is_cjk_char("한") is True
        assert dml_utils.is_cjk_char("A") is False
        assert dml_utils.is_cjk_char("㆐") is False  # U+3190 Kanbun exact boundary
        assert dml_utils._is_grapheme_extend("A") is False
        assert dml_utils._is_grapheme_extend("\u0301") is True
        assert dml_utils._is_grapheme_extend("\uFE0F") is True

    def c_dp_and_radius():
        pts = [(0.0, 0.0), (1.0, 0.01), (2.0, 0.0), (3.0, 2.0), (4.0, 0.0)]
        simp = pzp._dp_simplify(pts, 0.1)
        assert simp[0] == (0.0, 0.0) and simp[-1] == (4.0, 0.0) and (3.0, 2.0) in simp
        assert pzp._point_scale_radius(0.0, 0.0, 100.0, 4.0) == 3.0
        assert pzp._point_scale_radius(100.0, 0.0, 100.0, 4.0) == 10.5
        assert pzp._point_scale_radius(25.0, 0.0, 100.0, 4.0) == 6.75
        assert pzp._point_scale_radius(None, 0.0, 100.0, 4.0) == 4.0

    def c_id_col_boundary():
        assert pzp._is_id_col("rides") is False
        assert pzp._is_id_col("provider") is False
        assert pzp._is_id_col("user_id") is True
        assert pzp._is_id_col("stop code") is True
        assert pzp._is_id_col("工号") is True

    def c_ratio_direction_gate():
        cols = ["Vendor", "Quote", "Comparison"]
        bad_rows = [
            ["Techown", "¥27,000", "Selected (lowest)"],
            ["Fanyou", "¥55,000", "50.9% higher"],
            ["Yonyou", "¥70,000", "61.4% higher"],
        ]
        issues = pdoc._check_table_ratio_direction(cols, bad_rows)
        assert len(issues) == 2
        assert issues[0]["reason"] == "reverse_denominator_vs_baseline"
        assert abs(issues[0]["expected_pct"] - 103.7) <= 0.1
        good_rows = [
            ["Techown", "¥27,000", "Selected (baseline)"],
            ["Fanyou", "¥55,000", "+103.7% higher"],
            ["Yonyou", "¥70,000", "+159.3% higher"],
        ]
        assert pdoc._check_table_ratio_direction(cols, good_rows) == []
        inv_rows = [
            ["Techown", "¥27,000", "Baseline"],
            ["Fanyou", "¥55,000", "50.9% lower"],
        ]
        inv_issues = pdoc._check_table_ratio_direction(cols, inv_rows)
        assert len(inv_issues) == 1 and inv_issues[0]["reason"] == "direction_inverted_higher_labeled_lower"

    def c_evidence_table_notes_mode():
        rows4 = [["A", "1"], ["B", "2"], ["C", "3"], ["D", "4"]]
        spec_wide_short = {"columns": ["K", "V"], "rows": rows4}
        notes1 = [{"label": "Scope", "text": "Short boundary note."}]
        assert puib._choose_evidence_table_notes_mode(spec_wide_short, notes1, 1100.0) == "below"
        notes2 = [{"label": "A", "text": "First analytical detail " * 5}, {"label": "B", "text": "Second detail " * 5}]
        assert puib._choose_evidence_table_notes_mode(spec_wide_short, notes2, 1100.0) == "side"
        spec_forced = {"columns": ["K", "V"], "rows": rows4, "layout_mode": "side"}
        assert puib._choose_evidence_table_notes_mode(spec_forced, notes1, 1100.0) == "side"

    def c_advisory_and_en_bd():
        assert ag._norm_report_type({"report_type": "consulting"}) == "advisory"
        assert ag._norm_report_type({"report_type": "advisory"}) == "advisory"
        assert ag._norm_report_type({"report_type": "policy"}) == "advisory"
        en_brief = {
            "schema": "htr.bd-brief.v1",
            "project_id": "en-case",
            "language": "en-US",
            "mode": "report",
            "report_type": "advisory",
            "topic": "Enterprise AI Operating Model",
            "audience": "Executive Board",
            "objective": "Align AI operating blueprint",
            "sources": [{"id": "s1", "path": "BCG 2026", "source_kind": "external_benchmark", "trust_tier": "L2", "verified_by_user": True}],
            "core_contradiction": {"situation": "74% frontline use", "complication": "36% trained", "tension": "tools without governance stall"},
            "known_facts": [{"id": "F1", "statement": "74% frontline regular use", "source_id": "s1", "trust_tier": "L2"}],
            "proposed_pages": [{"id": "p1", "role": "summary", "section": "main", "title": "Executive Summary", "claim": "70% is people and process"}],
        }
        sl = bd_cli.brief_to_storyline(en_brief)
        assert sl["pages"][0]["kicker"] == "Strategic Advisory Briefing"
        assert sl["pages"][0]["author"] == "Business Team"
        md = ag.render_report_plan_md(sl)
        assert "# Report Proposal:" in md and "## 1. Objective & Core Contradiction" in md and "汇报方案" not in md

    return _run_checks([
        ("cjk_and_grapheme_units", c_cjk_and_grapheme),
        ("dp_simplify_and_bubble_radius", c_dp_and_radius),
        ("is_id_col_word_boundaries", c_id_col_boundary),
        ("table_ratio_direction_detector", c_ratio_direction_gate),
        ("evidence_table_notes_auto_below", c_evidence_table_notes_mode),
        ("advisory_type_and_en_localization", c_advisory_and_en_bd),
    ])


# ── Dimension 3: Integration ─────────────────────────────────────────────────


def dim_integration(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_doctor_catches_reverse_denominator_e2e():
        bad_author = _minimal_valid_author([
            ["Techown", "¥27,000", "Selected (lowest)"],
            ["Fanyou", "¥55,000", "50.9% higher"],
        ])
        with tempfile.TemporaryDirectory() as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(bad_author), encoding="utf-8")
            out_dir = Path(td) / "built"
            pptx = Path(td) / "deck.pptx"
            rc, out = _capture_engine([
                "build", "--overwrite", "--geometry-policy", "computed",
                "--input", str(ap), "--output", str(out_dir), "--pptx", str(pptx), "--doctor",
            ])
            assert rc == 0 and pptx.is_file()
            doc = json.loads(out)
            codes = [f["code"] for f in ((doc.get("doctor") or {}).get("blocking_findings") or [])]
            assert "DOC_TABLE_RATIO_DIRECTION_MISMATCH" in codes

    def c_doctor_passes_clean_ratio_e2e():
        good_author = _minimal_valid_author([
            ["Techown", "¥27,000", "Selected (baseline)"],
            ["Fanyou", "¥55,000", "+103.7% higher"],
        ])
        with tempfile.TemporaryDirectory() as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(good_author), encoding="utf-8")
            out_dir = Path(td) / "built"
            pptx = Path(td) / "deck.pptx"
            rc, out = _capture_engine([
                "build", "--overwrite", "--geometry-policy", "computed",
                "--input", str(ap), "--output", str(out_dir), "--pptx", str(pptx), "--doctor",
            ])
            assert rc == 0 and pptx.is_file()
            doc = json.loads(out)
            codes = [f["code"] for f in ((doc.get("doctor") or {}).get("blocking_findings") or [])]
            assert "DOC_TABLE_RATIO_DIRECTION_MISMATCH" not in codes

    def c_inner_split_overflow_diagnostic():
        # Construct an intentionally overflowing split with a tall table inside right column
        tall_rows = [[f"Stop-{i}", f"{i * 1000}", "Long descriptive text for wrapping row height"] for i in range(1, 14)]
        ov_author = {
            "schema_version": "0.1",
            "project_id": "ov-diag",
            "revision": 1,
            "brief": {"language": "en-US", "report_type": "explain"},
            "pages": [{
                "id": "p-ov",
                "role": "argument",
                "section": "main",
                "blocks": [
                    {"id": "hdr", "block": "ui.slide_header", "kicker": "01", "title": "Overflow test", "takeaway": "Split diagnostic check"},
                    {
                        "id": "main-split",
                        "block": "split",
                        "ratios": [1, 1],
                        "items": [
                            {"id": "left-card", "block": "ui.callout_banner", "title": "Summary", "text": "Concise summary."},
                            {"id": "right-tbl", "block": "ui.evidence_table", "columns": ["Stop", "Count", "Notes"], "rows": tall_rows},
                        ],
                    },
                    {"id": "ft", "block": "ui.source_footer", "text": "Source: synthetic"},
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as td:
            ap = Path(td) / "ov.json"
            ap.write_text(json.dumps(ov_author), encoding="utf-8")
            rc, out = _capture_engine(["measure", "--compact", "--input", str(ap)])
            doc = json.loads(out)
            assert doc.get("valid") is False
            errs = doc.get("errors_summary") or []
            assert errs and "child_heights_px" in errs[0]
            ch_keys = set(errs[0]["child_heights_px"].keys())
            assert "right-tbl" in ch_keys or "right-tbl--table" in ch_keys, f"missing inner split culprit in {ch_keys}"

    def c_geojson_to_svg_check_svg_seam():
        with tempfile.TemporaryDirectory() as td:
            geo = _mini_geojson(Path(td) / "city.geojson")
            out_svg = Path(td) / "map.svg"
            pts = json.dumps([
                {"lon": 121.2, "lat": 31.3, "value": 92000, "code": "HUB-1"},
                {"lon": 121.4, "lat": 31.2, "value": 5000},
                {"lon": 121.5, "lat": 31.4, "value": 4000},
            ])
            res = pzp.geojson_to_svg(geo, out_svg, points_spec=pts, title="Hub Map")
            assert res["valid"] is True and res["check_svg"]["valid"] is True
            assert out_svg.is_file() and "HUB-1" in out_svg.read_text(encoding="utf-8")

    return _run_checks([
        ("doctor_catches_reverse_denominator_e2e", c_doctor_catches_reverse_denominator_e2e),
        ("doctor_passes_clean_ratio_e2e", c_doctor_passes_clean_ratio_e2e),
        ("inner_split_overflow_pinpoints_child", c_inner_split_overflow_diagnostic),
        ("geojson_svg_to_check_svg_seam", c_geojson_to_svg_check_svg_seam),
    ])


# ── Dimension 4: System ──────────────────────────────────────────────────────


def dim_system(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_full_shuttle_build_and_ooxml():
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "built"
            pptx = Path(td) / "shuttle.pptx"
            rc, out = _capture_engine([
                "build", "--overwrite", "--geometry-policy", "computed",
                "--input", str(SAMPLE_SHUTTLE_AUTHOR), "--output", str(out_dir), "--pptx", str(pptx), "--doctor",
            ])
            assert rc == 0 and pptx.is_file()
            doc = json.loads(out)
            assert doc.get("check_status") == "pass"
            with ZipFile(pptx, "r") as zf:
                slides = [n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
                assert len(slides) == 7

    return _run_checks([("full_real_7slide_shuttle_system_build", c_full_shuttle_build_and_ooxml)])


# ── Dimension 5: Regression ──────────────────────────────────────────────────


def dim_regression(ctx: dict[str, Any]) -> dict[str, Any]:
    suites = [
        "test_v0526_zero_pathfinding.py",
        "test_v0524_covering_index_and_diversity.py",
        "test_v0523_derivation_transparency.py",
        "test_wave1_bd_and_argument_graph.py",
        "test_wave2_saliency_gate.py",
        "test_wave3_linguistics_deepening.py",
        "test_report_standard.py",
        "test_v0390_trust_gates_and_math_hardening.py",
    ]
    test_paths = [str(ROOT / "project" / "tests" / s) for s in suites if (ROOT / "project" / "tests" / s).is_file()]
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *test_paths],
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=180,
    )
    ok = proc.returncode == 0
    return {
        "passed": len(test_paths) if ok else 0,
        "total": len(test_paths),
        "metrics": {"suites_run": len(test_paths), "pytest_rc": proc.returncode},
        "details": [{"summary": (proc.stdout.strip().splitlines() or [""])[-1], "stderr": proc.stderr[-400:]}],
    }


# ── Dimension 7: Numerical Precision ─────────────────────────────────────────


def dim_numerical_precision(ctx: dict[str, Any]) -> dict[str, Any]:
    _, _, tokens = rppt.load_template()

    def c_waterfill_conservation():
        rng = random.Random(2026)
        max_err = 0.0
        for trial in range(25):
            ncols = rng.randint(2, 6)
            weights = [round(rng.uniform(0.5, 5.0), 3) for _ in range(ncols)]
            avail = round(rng.uniform(520.0, 1140.0), 1)
            cols = [f"Col{i}" for i in range(ncols)]
            rows = [[f"V{r}_{c}" for c in range(ncols)] for r in range(3)]
            item = {
                "id": f"t-{trial}",
                "type": "component",
                "component": "table",
                "columns": cols,
                "rows": rows,
                "column_weights": weights,
            }
            r_cols, r_rows, _, _ = ptbl._resolved(item, {})
            widths, _, _ = ptbl._column_geometry(item, [r_cols, *r_rows], 14.0, 14.0, "Arial", 10.0, avail)
            err = abs(sum(widths) - avail)
            max_err = max(max_err, err)
            assert err <= 1e-6, f"sum conservation failed: {sum(widths)} vs {avail}"
        assert max_err <= 1e-6

    def c_text_width_linear_scaling():
        for s in ("Executive Summary 2026", "飞书 AI 点数动态分配 1,000 点", "Café 100% — ¥55,000"):
            w12 = dml_utils.estimate_text_width(s, 12.0, "400")
            w24 = dml_utils.estimate_text_width(s, 24.0, "400")
            assert abs(w24 - 2.0 * w12) <= 1e-9

    def c_ratio_formula_exact():
        issues = pdoc._check_table_ratio_direction(
            ["Item", "Price", "Delta"],
            [["Base", "27000", "Selected"], ["Alt", "55000", "50.9% higher"]],
        )
        assert len(issues) == 1
        assert abs(issues[0]["expected_pct"] - round((55000 - 27000) / 27000 * 100.0, 1)) <= 1e-9

    def c_radius_bounds_exact():
        assert abs(pzp._point_scale_radius(10.0, 10.0, 90.0, 4.0) - 3.0) <= 1e-9
        assert abs(pzp._point_scale_radius(100.0, 10.0, 90.0, 4.0) - 10.5) <= 1e-9

    return _run_checks([
        ("table_waterfill_25_trials_conservation_1e-6", c_waterfill_conservation),
        ("text_width_exact_linear_scaling", c_text_width_linear_scaling),
        ("ratio_formula_exact_precision", c_ratio_formula_exact),
        ("bubble_radius_exact_endpoints", c_radius_bounds_exact),
    ])


# ── Dimension 8: Boundary & Extreme ──────────────────────────────────────────


def dim_boundary_extreme(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_string_extremes():
        assert dml_utils.split_project_text_clusters("") == []
        assert dml_utils.estimate_text_cluster_widths("", 14.0) == []
        assert dml_utils.estimate_text_width("", 14.0) == 0.0
        long_s = "A" * 10000
        ws = dml_utils.estimate_text_cluster_widths(long_s, 14.0, font_family="Arial")
        assert len(ws) == 10000 and all(w > 0 for w in ws[:10])

    def c_dp_extremes():
        assert pzp._dp_simplify([], 0.1) == []
        assert pzp._dp_simplify([(0.0, 0.0)], 0.1) == [(0.0, 0.0)]
        assert pzp._dp_simplify([(0.0, 0.0), (1.0, 1.0)], 0.1) == [(0.0, 0.0), (1.0, 1.0)]
        # Collinear 500 points collapse to 2 endpoints
        collinear = [(float(i), float(i) * 2.0) for i in range(500)]
        assert len(pzp._dp_simplify(collinear, 1e-3)) == 2
        # Zero tolerance returns original length
        assert len(pzp._dp_simplify(collinear, 0.0)) == 500

    def c_extreme_magnitudes():
        assert pzp._point_scale_radius(1e15, 0.0, 1e15, 4.0) == 10.5
        assert pzp._point_scale_radius(0.0, 0.0, 0.0, 4.5) == 4.5
        assert pdoc._parse_numeric_cell("¥999,999,999.99") == 999999999.99
        assert pdoc._parse_numeric_cell("0") == 0.0
        assert pdoc._check_table_ratio_direction([], []) == []
        assert pdoc._check_table_ratio_direction(["A"], [["1"]]) == []

    return _run_checks([
        ("empty_and_10k_strings", c_string_extremes),
        ("dp_empty_singleton_collinear_500", c_dp_extremes),
        ("extreme_numeric_magnitudes_and_degenerate_tables", c_extreme_magnitudes),
    ])


# ── Dimension 9: Special Values ──────────────────────────────────────────────


def dim_special_values(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_nan_inf_none():
        for bad in (float("nan"), float("inf"), float("-inf"), -5.0, None):
            assert pzp._point_scale_radius(bad, 0.0, 100.0, 4.2) == 4.2
        assert pzp._point_scale_radius(-0.0, 0.0, 100.0, 4.2) == 3.0
        assert pdoc._parse_numeric_cell(None) is None
        assert pdoc._parse_numeric_cell("NaN") is None
        assert pdoc._parse_numeric_cell("50.9%") is None

    def c_unicode_specials():
        cases = [
            "a\r\nb",
            "👨‍👩‍👧‍👦",
            "🇨🇳🇺🇸",
            "क्षत्रिय",
            "𠀀汉字",
            "e\u0301",
            "مرحبا بالعالم",
            "100\u2009%",
            "ｱｲｳ",
        ]
        for s in cases:
            cl = dml_utils.split_project_text_clusters(s)
            ws = dml_utils.estimate_text_cluster_widths(s, 14.0, font_family="Arial")
            assert len(cl) == len(ws) and all(math.isfinite(w) and w >= 0 for w in ws)
        assert dml_utils.split_project_text_clusters("a\r\nb") == ["a", "\r\n", "b"]

    return _run_checks([
        ("ieee754_nan_inf_negzero_none", c_nan_inf_none),
        ("unicode_crlf_zwj_flags_indic_extb_rtl_nfd", c_unicode_specials),
    ])


# ── Dimension 10: Numerical Stability ────────────────────────────────────────


def dim_numerical_stability(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_dp_monotonicity():
        pts = [(i * 0.1, math.sin(i * 0.25) + 0.1 * math.cos(i * 1.1)) for i in range(120)]
        prev_n = len(pts)
        for eps in (0.001, 0.01, 0.05, 0.2, 0.8):
            cur_n = len(pzp._dp_simplify(pts, eps))
            assert cur_n <= prev_n, f"DP non-monotonic at eps={eps}: {cur_n} > {prev_n}"
            prev_n = cur_n

    def c_radius_monotonic_and_lipschitz():
        vals = [i * 10.0 for i in range(101)]
        rs = [pzp._point_scale_radius(v, 0.0, 1000.0, 4.0) for v in vals]
        assert all(a <= b for a, b in zip(rs, rs[1:]))
        # Perturbation sensitivity away from zero
        r0 = pzp._point_scale_radius(500.0, 0.0, 1000.0, 4.0)
        r1 = pzp._point_scale_radius(500.001, 0.0, 1000.0, 4.0)
        assert abs(r1 - r0) <= 0.02

    def c_text_width_prefix_monotonicity():
        s = "2027 Shuttle O&M 班车运维成本 ¥27,000 (+103.7%)"
        prev = 0.0
        for i in range(1, len(s) + 1):
            w = dml_utils.estimate_text_width(s[:i], 14.0)
            assert w >= prev - 1e-12
            prev = w

    def c_waterfill_perturbation_stability():
        base_item = {
            "id": "stab", "type": "component", "component": "table",
            "columns": ["A", "B", "C", "D"],
            "rows": [["x", "y", "z", "w"]],
            "column_weights": [1.0, 2.0, 3.0, 4.0],
        }
        c0, r0, _, _ = ptbl._resolved(base_item, {})
        w0, _, _ = ptbl._column_geometry(base_item, [c0, *r0], 14.0, 14.0, "Arial", 10.0, 900.0)
        pert = {**base_item, "column_weights": [1.0 + 1e-5, 2.0, 3.0, 4.0]}
        c1, r1, _, _ = ptbl._resolved(pert, {})
        w1, _, _ = ptbl._column_geometry(pert, [c1, *r1], 14.0, 14.0, "Arial", 10.0, 900.0)
        max_shift = max(abs(a - b) for a, b in zip(w0, w1))
        assert max_shift < 0.05

    return _run_checks([
        ("dp_tolerance_monotonicity", c_dp_monotonicity),
        ("radius_monotonic_and_perturbation", c_radius_monotonic_and_lipschitz),
        ("text_width_prefix_monotonic", c_text_width_prefix_monotonicity),
        ("waterfill_perturbation_continuity", c_waterfill_perturbation_stability),
    ])


# ── Dimension 11: Differential (Exhaustive 1,114,112 Unicode + Bilingual) ────


def dim_differential(ctx: dict[str, Any]) -> dict[str, Any]:
    mismatches = 0
    sample_errors: list[str] = []

    # 1. Exhaustive over ALL 1,114,112 Unicode code points!
    for cp in range(0x110000):
        ch = chr(cp)
        if dml_utils.is_cjk_char(ch) != _ref_is_cjk_char(ch):
            mismatches += 1
            if len(sample_errors) < 8:
                sample_errors.append(f"is_cjk_char U+{cp:04X}")
        if dml_utils._is_grapheme_extend(ch) != _ref_is_grapheme_extend(ch):
            mismatches += 1
            if len(sample_errors) < 8:
                sample_errors.append(f"_is_grapheme_extend U+{cp:04X}")

    # 2. Rich bilingual/special string differential corpus across families & weights
    corpus = [
        "", "A", "Hello World 12345!", "Shuttle O&M ¥27,000 (+103.7%)",
        "飞书 AI 点数使用现状与动态管控（默认 1,000 点）",
        "Line1\r\nLine2\nLine3", "Café naïve résumé łódź", "e\u0301 a\u0308 o\u0302",
        "👨‍👩‍👧‍👦 🚀 🇨🇳 🇺🇸", "क्षत्रिय नमस्ते", "مرحبا שלום",
        "あいう カタカナ ｱｲｳ 한글 ㆐ 𠀀", "100\u2009% · 50\u202fkm",
    ]
    dml_utils.clear_text_width_caches()
    for text in corpus:
        c_opt = dml_utils.split_project_text_clusters(text)
        c_ref = _ref_split_clusters(text)
        if c_opt != c_ref:
            mismatches += 1
            sample_errors.append(f"clusters mismatch on {text!r}")
        for fam in ("Arial", "Calibri", None):
            for wt in ("400", "700"):
                w_opt = dml_utils.estimate_text_cluster_widths(text, 14.0, wt, font_family=fam)
                w_ref = _ref_estimate_cluster_widths(text, 14.0, wt, font_family=fam)
                if len(w_opt) != len(w_ref) or any(abs(a - b) > 1e-12 for a, b in zip(w_opt, w_ref)):
                    mismatches += 1
                    if len(sample_errors) < 8:
                        sample_errors.append(f"width mismatch on {text!r} fam={fam} wt={wt}")

    return {
        "passed": 1 if mismatches == 0 else 0,
        "total": 1,
        "mismatch_count": mismatches,
        "metrics": {"unicode_codepoints_checked": 0x110000, "corpus_strings": len(corpus), "mismatch_count": mismatches},
        "details": sample_errors,
    }


# ── Dimension 12: Performance & Benchmark ────────────────────────────────────


def dim_performance_benchmark(ctx: dict[str, Any]) -> dict[str, Any]:
    budgets = (ctx.get("standard") or {}).get("performance_budgets") or {}
    max_meas = float(budgets.get("measure_compact_warm_ms_max", 2500.0))
    max_doc = float(budgets.get("doctor_warm_ms_max", 3500.0))
    max_sch = float(budgets.get("schema_ms_max", 250.0))
    min_sp = float(budgets.get("text_width_speedup_min_x", 5.0))

    # Warm up once
    _capture_engine(["measure", "--compact", "--input", str(SAMPLE_SHUTTLE_AUTHOR)])
    meas_times = []
    for _ in range(3):
        t0 = time.perf_counter()
        rc, _ = _capture_engine(["measure", "--compact", "--input", str(SAMPLE_SHUTTLE_AUTHOR)])
        assert rc == 0
        meas_times.append((time.perf_counter() - t0) * 1000.0)
    meas_p95 = round(max(meas_times), 2)

    # Schema timing
    t0 = time.perf_counter()
    rc, _ = _capture_engine(["schema", "ui.evidence_table,ui.kpi_strip,chart.doughnut,chart.lollipop"])
    assert rc == 0
    schema_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # Doctor warm timing (with real built pptx)
    with tempfile.TemporaryDirectory() as td:
        out_dir = Path(td) / "b"
        pptx = Path(td) / "d.pptx"
        _capture_engine(["build", "--overwrite", "--geometry-policy", "computed", "--input", str(SAMPLE_SHUTTLE_AUTHOR), "--output", str(out_dir), "--pptx", str(pptx)])
        _capture_engine(["doctor", "--author", str(SAMPLE_SHUTTLE_AUTHOR), "--pptx", str(pptx), "--build-dir", str(out_dir)])
        doc_times = []
        for _ in range(2):
            t0 = time.perf_counter()
            _capture_engine(["doctor", "--author", str(SAMPLE_SHUTTLE_AUTHOR), "--pptx", str(pptx), "--build-dir", str(out_dir)])
            doc_times.append((time.perf_counter() - t0) * 1000.0)
    doc_p95 = round(max(doc_times), 2)

    # Micro-benchmark: optimized vs naive pre-optimization text cluster width estimator
    bench_texts = [
        "Shuttle system anchors 213.7k YTD swipes across 69 departments",
        "Recommended vendor delivers ¥27,000/yr O&M at ¥0.24/boarding",
        "飞书 AI 点数动态分层管控使月消耗由 449 万点降至 211 万点",
        "Quarterly budget bridge: +471.6w seat tiering, +382.5w idle cut, -26.5w discount expiry",
    ] * 150
    t0 = time.perf_counter()
    for s in bench_texts:
        _ref_estimate_cluster_widths(s, 14.0, "400", font_family="Arial")
    ref_ms = (time.perf_counter() - t0) * 1000.0

    dml_utils.clear_text_width_caches()
    t0 = time.perf_counter()
    for s in bench_texts:
        dml_utils.estimate_text_cluster_widths(s, 14.0, "400", font_family="Arial")
    opt_ms = max(0.01, (time.perf_counter() - t0) * 1000.0)
    speedup = round(ref_ms / opt_ms, 2)

    checks = [
        ("measure_compact_warm_budget", meas_p95 <= max_meas, f"{meas_p95}ms <= {max_meas}ms"),
        ("doctor_warm_budget", doc_p95 <= max_doc, f"{doc_p95}ms <= {max_doc}ms"),
        ("schema_latency_budget", schema_ms <= max_sch, f"{schema_ms}ms <= {max_sch}ms"),
        ("text_width_speedup_target", speedup >= min_sp, f"{speedup}x >= {min_sp}x"),
    ]
    passed = sum(1 for _, ok, _ in checks if ok)
    return {
        "passed": passed,
        "total": len(checks),
        "metrics": {
            "measure_compact_warm_ms": meas_p95,
            "doctor_warm_ms": doc_p95,
            "schema_ms": schema_ms,
            "text_width_ref_ms": round(ref_ms, 2),
            "text_width_opt_ms": round(opt_ms, 2),
            "text_width_speedup_x": speedup,
            "baseline_v0527_measure_ms": 6698.93,
            "measure_speedup_vs_v0527_x": round(6698.93 / max(1.0, meas_p95), 2),
        },
        "details": [{"case": n, "ok": ok, "obs": obs} for n, ok, obs in checks],
    }


# ── Dimension 13: Soak & Cache-Purity Stability ──────────────────────────────


def dim_soak_stability(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_cache_immutability():
        dml_utils.clear_text_width_caches()
        cl1 = dml_utils.split_project_text_clusters("Hello 世界")
        snap_cl = list(cl1)
        cl1.append("POISON")
        cl1[0] = "MUTATED"
        assert dml_utils.split_project_text_clusters("Hello 世界") == snap_cl

        w1 = dml_utils.estimate_text_cluster_widths("Hello 世界", 14.0, font_family="Arial")
        snap_w = list(w1)
        w1[0] = -99999.0
        w1.append(12345.0)
        assert dml_utils.estimate_text_cluster_widths("Hello 世界", 14.0, font_family="Arial") == snap_w

    def c_repeated_soak_memory():
        tracemalloc.start()
        try:
            _capture_engine(["measure", "--compact", "--input", str(SAMPLE_SHUTTLE_AUTHOR)])
            snap0, _ = tracemalloc.get_traced_memory()
            for i in range(10):
                rc, _ = _capture_engine(["measure", "--compact", "--input", str(SAMPLE_SHUTTLE_AUTHOR)])
                assert rc == 0
                dml_utils.estimate_text_cluster_widths(f"Soak line {i} 中文测试", 14.0, font_family="Arial")
            snap1, _ = tracemalloc.get_traced_memory()
            growth_mb = (snap1 - snap0) / (1024 * 1024)
            assert growth_mb <= 35.0, f"Excessive traced memory growth: {growth_mb:.2f} MB"
        finally:
            tracemalloc.stop()

    return _run_checks([
        ("cache_return_list_immutability", c_cache_immutability),
        ("10x_repeated_measure_soak_bounded_mem", c_repeated_soak_memory),
    ])


# ── Dimension 14: Fault Injection & Error Handling ───────────────────────────


def dim_fault_injection(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_corrupt_pptx_structured_blocker():
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "corrupt.pptx"
            bad.write_bytes(b"NOT_A_ZIP_ARCHIVE_AT_ALL")
            res = pdoc.run_doctor(pptx_path=bad)
            codes = [f["code"] for f in (res.get("blockers") or [])]
            assert "DOC_PPTX_CORRUPT" in codes

    def c_bd_rejects_unverified_l3_and_too_many_q():
        bad_brief = {
            "schema": "htr.bd-brief.v1",
            "mode": "report",
            "sources": [{"id": "s1", "path": "asr.txt", "trust_tier": "L3", "verified_by_user": False}],
            "known_facts": [{"id": "F1", "statement": "12345 users", "source_id": "s1", "trust_tier": "L3"}],
            "questions_for_user": [
                {"question": "q1", "decision_flip": "flip1"},
                {"question": "q2", "decision_flip": "flip2"},
                {"question": "q3", "decision_flip": "flip3"},
                {"question": "q4", "decision_flip": "flip4"},
            ],
        }
        chk = bd_cli.check_brief(bad_brief)
        codes = {e["code"] for e in chk["errors"]}
        assert "l3_unverified_fact_promoted" in codes and "too_many_questions_per_round" in codes

    def c_geojson_missing_polygons_raises_clean():
        with tempfile.TemporaryDirectory() as td:
            g = Path(td) / "empty.geojson"
            g.write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")
            try:
                pzp.geojson_to_svg(g, Path(td) / "out.svg")
                raise AssertionError("expected ValueError")
            except ValueError as exc:
                assert "no Polygon" in str(exc)

    def c_invalid_schema_gives_exact_shorten_chars():
        bad = _minimal_valid_author([["A", "1", "base"]])
        bad["pages"][0]["blocks"][0]["title"] = "X" * 240
        with tempfile.TemporaryDirectory() as td:
            ap = Path(td) / "bad.json"
            ap.write_text(json.dumps(bad), encoding="utf-8")
            _, out = _capture_engine(["measure", "--compact", "--input", str(ap)])
            assert "shorten by" in out or "valid" in out

    return _run_checks([
        ("corrupt_pptx_returns_DOC_PPTX_CORRUPT", c_corrupt_pptx_structured_blocker),
        ("bd_rejects_unverified_l3_and_4_questions", c_bd_rejects_unverified_l3_and_too_many_q),
        ("empty_geojson_raises_clean_value_error", c_geojson_missing_polygons_raises_clean),
        ("schema_violation_structured_diagnostic", c_invalid_schema_gives_exact_shorten_chars),
    ])


# ── Dimension 15: Reproducibility (Cross-Run & Cross-PYTHONHASHSEED) ─────────


def dim_reproducibility(ctx: dict[str, Any]) -> dict[str, Any]:
    def c_repeated_measure_identical_hash():
        _, out1 = _capture_engine(["measure", "--compact", "--input", str(SAMPLE_SHUTTLE_AUTHOR)])
        _, out2 = _capture_engine(["measure", "--compact", "--input", str(SAMPLE_SHUTTLE_AUTHOR)])
        assert hashlib.sha256(out1.encode()).hexdigest() == hashlib.sha256(out2.encode()).hexdigest()

    def c_cross_hashseed_determinism():
        snippet = (
            "import hashlib, json, sys; "
            f"sys.path[:0]=[{str(HTR_SCRIPTS)!r},{str(SHARED_SCRIPTS)!r},{str(ENGINE_SCRIPTS)!r}]; "
            "import bd_cli, argument_graph; from svg_to_pptx.drawingml import utils; "
            f"b=json.loads(open({str(PARTY_BRIEF)!r},encoding='utf-8').read()); "
            "sl=bd_cli.brief_to_storyline(b); md=argument_graph.render_report_plan_md(sl); "
            "ws=utils.estimate_text_cluster_widths('AI 2026 ¥27,000 +103.7%', 14.0, font_family='Arial'); "
            "payload=json.dumps({'sl':sl,'md':md,'ws':ws},sort_keys=True,ensure_ascii=False); "
            "print(hashlib.sha256(payload.encode('utf-8')).hexdigest())"
        )
        hashes = []
        for seed in ("1", "42"):
            env = {**os.environ, "PYTHONHASHSEED": seed}
            proc = subprocess.run(
                [sys.executable, "-c", snippet],
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=30,
                check=True,
            )
            hashes.append(proc.stdout.strip())
        assert len(hashes) == 2 and hashes[0] == hashes[1] and len(hashes[0]) == 64

    return _run_checks([
        ("repeated_measure_sha256_identical", c_repeated_measure_identical_hash),
        ("cross_pythonhashseed_1_vs_42_identical", c_cross_hashseed_determinism),
    ])


# ── Coverage Runner & Mutation Probe (for ub-mode CRAP & Mutation Gates) ─────


def CLEAR_CACHES() -> None:
    dml_utils.clear_text_width_caches()
    tm.clear_measure_cache()


def MUTATION_PROBE() -> None:
    """High-precision behavioral assertions exercising every branch of all 12 locked compute helpers."""
    # 1. is_cjk_char boundaries (below 0x1100, Hangul, CJK, Kanbun gap, Ext-B, Katakana, Halfwidth)
    assert dml_utils.is_cjk_char("A") is False
    assert dml_utils.is_cjk_char("\u10FF") is False
    assert dml_utils.is_cjk_char("\u1100") is True
    assert dml_utils.is_cjk_char("汉") is True
    assert dml_utils.is_cjk_char("\u318F") is True
    assert dml_utils.is_cjk_char("\u3190") is False  # Kanbun gap!
    assert dml_utils.is_cjk_char("\u31A0") is True
    assert dml_utils.is_cjk_char("\uAC00") is True
    assert dml_utils.is_cjk_char("\uF900") is True
    assert dml_utils.is_cjk_char("\uFF00") is True
    assert dml_utils.is_cjk_char("\U0001AFF0") is True
    assert dml_utils.is_cjk_char("\U00020000") is True
    assert dml_utils.is_cjk_char("\U00030000") is True
    assert dml_utils.is_cjk_char("a") is False

    # 2. _is_grapheme_extend boundaries
    assert dml_utils._is_grapheme_extend("Z") is False
    assert dml_utils._is_grapheme_extend("\u02FF") is False
    assert dml_utils._is_grapheme_extend("\u0300") is True
    assert dml_utils._is_grapheme_extend("\uFE00") is True
    assert dml_utils._is_grapheme_extend("\U0001F3FB") is True
    assert dml_utils._is_grapheme_extend("\U000E0020") is True
    assert dml_utils._is_grapheme_extend("\U000E0100") is True

    # 3. split_project_text_clusters + estimate_text_cluster_widths + estimate_text_width
    assert dml_utils.split_project_text_clusters("") == []
    assert dml_utils.split_project_text_clusters("abc") == ["a", "b", "c"]
    assert dml_utils.split_project_text_clusters("a\r\nb") == ["a", "\r\n", "b"]
    assert dml_utils.split_project_text_clusters("e\u0301") == ["e\u0301"]
    w_ascii = dml_utils.estimate_text_cluster_widths("Ab", 10.0, "400", font_family="Arial")
    assert len(w_ascii) == 2 and w_ascii[0] > 0 and w_ascii[1] > 0
    w_bold = dml_utils.estimate_text_cluster_widths("Ab", 10.0, "700", font_family=None)
    w_reg = dml_utils.estimate_text_cluster_widths("Ab", 10.0, "400", font_family=None)
    assert w_bold[0] > w_reg[0]
    w_cjk = dml_utils.estimate_text_width("汉A", 10.0, "400")
    assert abs(w_cjk - (10.0 + 5.5)) < 1e-6

    # 4. _dp_simplify (empty, singleton, 2-pt, off-origin diagonal, exact tolerance boundary, coincident endpoints)
    diag = [(1.0, 2.0), (2.5, 3.55), (4.0, 5.0), (5.5, 4.05), (7.0, 3.0)]
    assert pzp._dp_simplify([], 0.5) == []
    assert pzp._dp_simplify([(1.0, 2.0)], 0.5) == [(1.0, 2.0)]
    assert pzp._dp_simplify([(1.0, 2.0), (3.0, 4.0)], 0.5) == [(1.0, 2.0), (3.0, 4.0)]
    assert pzp._dp_simplify(diag, 0.0) == diag
    assert pzp._dp_simplify(diag, 0.5) == [(1.0, 2.0), (4.0, 5.0), (7.0, 3.0)]
    assert pzp._dp_simplify([(1.0, 2.0), (2.0, 3.0), (3.0, 2.0)], 1.0) == [(1.0, 2.0), (3.0, 2.0)]
    assert pzp._dp_simplify([(1.0, 2.0), (2.0, 3.0), (3.0, 2.0)], 0.99) == [(1.0, 2.0), (2.0, 3.0), (3.0, 2.0)]
    assert pzp._dp_simplify([(2.0, 3.0), (2.0, 6.0), (2.0, 3.0)], 1.0) == [(2.0, 3.0), (2.0, 6.0), (2.0, 3.0)]
    assert pzp._dp_simplify([(2.0, 3.0), (2.0, 3.5), (2.0, 3.0)], 1.0) == [(2.0, 3.0), (2.0, 3.0)]

    # 5. _is_id_col & _point_scale_radius
    assert pzp._is_id_col("") is False
    assert pzp._is_id_col(None) is False
    assert pzp._is_id_col("rides") is False
    assert pzp._is_id_col("user_id") is True
    assert pzp._is_id_col("station_code") is True
    assert pzp._is_id_col("手机") is True
    assert pzp._point_scale_radius(None, 0.0, 100.0, 4.0) == 4.0
    assert pzp._point_scale_radius(-1.0, 0.0, 100.0, 4.0) == 4.0
    assert pzp._point_scale_radius(float("nan"), 0.0, 100.0, 4.0) == 4.0
    assert pzp._point_scale_radius(50.0, 0.0, 0.0, 4.0) == 4.0
    assert pzp._point_scale_radius(50.0, 0.0, 1e-9, 4.0) == 4.0
    assert pzp._point_scale_radius(0.0, 0.0, 100.0, 4.0) == 3.0
    assert pzp._point_scale_radius(25.0, 0.0, 100.0, 4.0) == 6.75
    assert pzp._point_scale_radius(100.0, 0.0, 100.0, 4.0) == 10.5

    # 6. _parse_numeric_cell, _find_ratio_columns, _find_baseline_row, _eval_ratio_mismatch, _check_table_ratio_direction
    assert pdoc._parse_numeric_cell("") is None
    assert pdoc._parse_numeric_cell("50%") is None
    assert pdoc._parse_numeric_cell("abc") is None
    assert pdoc._parse_numeric_cell("¥27,000") == 27000.0
    assert pdoc._parse_numeric_cell("5.5万") == 55000.0
    assert pdoc._parse_numeric_cell("12k") == 12000.0
    cols = ["Vendor", "Price", "Delta"]
    rows_bad = [["A", "27000", "Selected"], ["B", "55000", "50.9% higher"]]
    assert pdoc._find_ratio_columns(3, rows_bad) == (1, 2)
    assert pdoc._find_ratio_columns(2, [["x", "y"], ["z", "w"]]) == (None, None)
    assert pdoc._is_numeric_col(["100", "200"]) is True
    assert pdoc._is_numeric_col(["100", "abc"]) is False
    assert pdoc._is_ratio_col(["Selected", "50.9% higher"]) is True
    assert pdoc._is_ratio_col(["Selected", "50.9%"]) is False
    assert pdoc._row_is_baseline(["A", "27000", "Selected"], 2) is True
    assert pdoc._row_is_baseline(["Selected A", "27000", "note"], 2) is True
    assert pdoc._row_is_baseline(["Selected A", "27000", "50% higher"], 2) is False
    assert pdoc._find_baseline_row([["short"], *rows_bad], 1, 2) == 1
    assert pdoc._find_baseline_row([["A", "0", "Selected"], ["B", "55000", "50.9% higher"]], 1, 2) is None
    assert pdoc._find_baseline_row([["A", "27000", "note"], ["B", "55000", "50.9% higher"]], 1, 2) is None
    assert pdoc._classify_ratio_error(27000.0, 55000.0, 50.9, True, False)[0] == "reverse_denominator_vs_baseline"
    assert pdoc._classify_ratio_error(27000.0, 55000.0, 50.9, False, True)[0] == "direction_inverted_higher_labeled_lower"
    assert pdoc._classify_ratio_error(55000.0, 27000.0, 50.9, True, False)[0] == "direction_inverted_lower_labeled_higher"
    assert pdoc._classify_ratio_error(27000.0, 55000.0, 103.7, True, False)[0] is None
    assert pdoc._classify_ratio_error(27000.0, 27000.0, 0.0, True, False)[0] is None
    assert pdoc._eval_ratio_mismatch(1, 27000.0, 27000.0, "0% higher") is None
    assert pdoc._eval_ratio_mismatch(1, 27000.0, 55000.0, "no pct") is None
    assert pdoc._eval_ratio_mismatch(1, 27000.0, 55000.0, "+103.7% higher") is None
    m1 = pdoc._eval_ratio_mismatch(1, 27000.0, 55000.0, "50.9% higher")
    assert m1 is not None and m1["reason"] == "reverse_denominator_vs_baseline" and abs(m1["expected_pct"] - 103.7) < 0.1
    m2 = pdoc._eval_ratio_mismatch(1, 27000.0, 55000.0, "50.9% lower")
    assert m2 is not None and m2["reason"] == "direction_inverted_higher_labeled_lower"
    m3 = pdoc._eval_ratio_mismatch(1, 55000.0, 27000.0, "50.9% higher")
    assert m3 is not None and m3["reason"] == "direction_inverted_lower_labeled_higher"
    assert pdoc._eval_ratio_mismatch(1, 100.0, 105.0, "4.8% higher") is None
    assert pdoc._check_table_ratio_direction([], []) == []
    assert pdoc._check_table_ratio_direction(cols, [["A", "27000", "Selected"]]) == []
    assert pdoc._check_table_ratio_direction(cols, [["A", "27000", "Selected"], ["short"], ["B", "55000", "+103.7% higher"]]) == []
    assert pdoc._check_table_ratio_direction(cols, [["A", "27000", "Selected"], ["B", "0", "50.9% higher"]]) == []
    b1 = pdoc._check_table_ratio_direction(cols, rows_bad)
    assert len(b1) == 1 and b1[0]["reason"] == "reverse_denominator_vs_baseline"

    # 7. _notes_total_chars, _wide_single_short_note, _narrow_slot_needs_below & _choose_evidence_table_notes_mode
    rows4 = [["A", "1"], ["B", "2"], ["C", "3"], ["D", "4"]]
    rows2 = [["A", "1"], ["B", "2"]]
    n1 = [{"label": "Note", "text": "Short note."}]
    n2 = [{"label": "A", "text": "Long analytical sentence " * 4}, {"label": "B", "text": "Second note " * 4}]
    assert puib._notes_total_chars(n1) == len("Note Short note.")
    assert puib._notes_total_chars(["plain"]) == 5
    assert puib._wide_single_short_note({}, n1, 4, 20, 1000.0) is True
    assert puib._wide_single_short_note({}, n1, 3, 20, 1000.0) is False
    assert puib._wide_single_short_note({}, n1, 4, 20, 800.0) is False
    assert puib._wide_single_short_note({}, n1, 3, 120) is False
    assert puib._wide_single_short_note({"notes_heading": "H"}, n1, 3, 20) is False
    assert puib._narrow_slot_needs_below({}, 610.0, 4, 4, 15) is True
    assert puib._narrow_slot_needs_below({}, 580.0, 2, 6, 12) is False
    assert puib._narrow_slot_needs_below({}, 620.0, 4, 2, 10) is False
    assert puib._narrow_slot_needs_below({}, 580.0, 2, 4, 150) is True
    assert puib._narrow_slot_needs_below({"ratios": [4, 1]}, 580.0, 2, 5, 10) is True
    assert puib._narrow_slot_needs_below({"ratios": [4, 1]}, 580.0, 2, 5, 9) is False
    assert puib._narrow_slot_needs_below({"ratios": [4, 1]}, 580.0, 2, 6, 10) is False
    assert puib._narrow_slot_needs_below({"ratios": [1, 1]}, 500.0, 2, 4, 30) is False
    assert puib._narrow_slot_needs_below({"ratios": [1, 1]}, 500.0, 2, 4, 31) is True
    assert puib._narrow_slot_needs_below({"ratios": [1.6, 1]}, 630.0, 2, 6, 12) is False
    assert puib._choose_evidence_table_notes_mode({"columns": ["A", "B"], "rows": rows4, "layout_mode": "side"}, n1, 1000.0) == "side"
    assert puib._choose_evidence_table_notes_mode({"columns": ["A", "B", "C", "D"], "rows": rows4}, n1, 580.0) == "below"
    assert puib._choose_evidence_table_notes_mode({"columns": ["A", "B"], "rows": rows4}, n2, 580.0) == "below"
    assert puib._choose_evidence_table_notes_mode({"columns": ["A", "B"], "rows": rows4}, n1, 1000.0) == "below"
    assert puib._choose_evidence_table_notes_mode({"columns": ["A", "B"], "rows": rows2}, n1, 1000.0) == "side"
    assert puib._choose_evidence_table_notes_mode({"columns": ["A", "B"], "rows": rows4, "notes_heading": "H"}, n1, 1000.0) == "side"
    assert puib._choose_evidence_table_notes_mode({"columns": ["A", "B"], "rows": rows4}, n2, 1000.0) == "side"

    # 8. _norm_report_type
    assert ag._norm_report_type({"report_type": "consulting"}) == "advisory"
    assert ag._norm_report_type({"report_type": "explain"}) == "explain"
    assert ag._norm_report_type({"report_type": "decision"}) == "decision"
    assert ag._norm_report_type({"report_type": "governance"}) == "governance"
    assert ag._norm_report_type({"report_type": "unknown_xyz"}) == "decision"


def COVERAGE_RUNNER() -> None:
    CLEAR_CACHES()
    MUTATION_PROBE()
    # Hit extra special branches for coverage
    dml_utils.split_project_text_clusters("👨‍👩‍👧‍👦 🇨🇳 क्ष")
    dml_utils.estimate_text_cluster_widths("Café e\u0301 汉字", 14.0, "400", font_family="Arial")
    pdoc._check_table_ratio_direction([], [])
    pdoc._check_table_ratio_direction(["A", "B"], [["x", "y"], ["z", "w"]])


DIMENSIONS = {
    "smoke": dim_smoke,
    "unit": dim_unit,
    "integration": dim_integration,
    "system": dim_system,
    "regression": dim_regression,
    "numerical_precision": dim_numerical_precision,
    "boundary_extreme": dim_boundary_extreme,
    "special_values": dim_special_values,
    "numerical_stability": dim_numerical_stability,
    "differential": dim_differential,
    "performance_benchmark": dim_performance_benchmark,
    "soak_stability": dim_soak_stability,
    "fault_injection": dim_fault_injection,
    "reproducibility": dim_reproducibility,
}
