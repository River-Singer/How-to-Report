"""HTR v1.5.0 Point-Vector Field & Dual-Graph Audit 16-Dimension + ub-mode Verification Suite.

Executed by `standalone-skills/compute-verification/scripts/verify_compute.py run`
against the locked standard `project/standards/htr-v1.5-point-vector-standard.json`.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time
import tracemalloc
from typing import Any

ROOT = Path(r"d:\Vscode Documents\How-to-report")
SHARED_SCRIPTS = ROOT / "project" / "skill-src" / "shared" / "scripts"
HTR_SCRIPTS = ROOT / "project" / "skill-src" / "how-to-report" / "scripts"
for p in (SHARED_SCRIPTS, HTR_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import point_vector_field as pvf  # noqa: E402
import presentation_zero_path as pzp  # noqa: E402
import saliency_gate as sg  # noqa: E402


_DUAL_ARROW_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 150">'
    '<polygon points="24,75 96,39 96,61 556,61 556,89 96,89 96,111" fill="#0077C8"/>'
    '<polygon points="1156,75 1084,39 1084,61 624,61 624,89 1084,89 1084,111" fill="#CB333B"/>'
    '<rect x="552" y="45" width="76" height="60" fill="#333F48"/>'
    '<text x="590" y="83" font-size="22" text-anchor="middle">双刃剑</text>'
    '</svg>'
)

_BACKWARDS_CYCLE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 250">'
    '<rect x="40" y="30" width="230" height="92" fill="#F4F5F6" stroke="#D8DCE0"/>'
    '<rect x="330" y="30" width="230" height="92" fill="#F4F5F6" stroke="#D8DCE0"/>'
    '<rect x="620" y="30" width="230" height="92" fill="#F4F5F6" stroke="#D8DCE0"/>'
    '<polygon points="278,76 318,58 318,94" fill="#0077C8"/>'
    '<polygon points="568,76 608,58 608,94" fill="#0077C8"/>'
    '<text x="155" y="75" font-size="20" text-anchor="middle">问题文化</text>'
    '<text x="445" y="75" font-size="20" text-anchor="middle">对标文化</text>'
    '<text x="735" y="75" font-size="20" text-anchor="middle">奋斗文化</text>'
    '</svg>'
)

_HEX_STATIC_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 132">'
    '<polygon points="24,66 44,36 400,36 420,66 400,96 44,96" fill="#F4F5F6" stroke="#D8DCE0"/>'
    '<polygon points="430,66 450,36 806,36 826,66 806,96 450,96" fill="#EAF2F8" stroke="#0077C8"/>'
    '<text x="222" y="70" font-size="18" text-anchor="middle">一、拿什么原料</text>'
    '<text x="628" y="70" font-size="18" text-anchor="middle">二、在哪建库</text>'
    '</svg>'
)


def _sample_scene() -> dict[str, Any]:
    return {
        "background": "#FFFFFF",
        "elements": [
            {"id": "p1-hdr--t", "type": "text", "frame": [48, 24, 900, 72], "font_size": 28, "bold": True, "text": "核心结论"},
            {"id": "p1-svg", "type": "canvas_svg", "frame": [50, 120, 1180, 150], "svg": _DUAL_ARROW_SVG},
            {"id": "p1-card--bg", "type": "rect", "frame": [50, 310, 560, 260], "fill": "#F8FAFC", "stroke": "#0077C8"},
            {"id": "p1-card--t", "type": "text", "frame": [68, 330, 520, 180], "font_size": 14, "text": "正向推广：核心目标与措施"},
            {"id": "p1-right--bg", "type": "rect", "frame": [670, 310, 560, 260], "fill": "#FEF2F2", "stroke": "#CB333B"},
            {"id": "p1-right--t", "type": "text", "frame": [688, 330, 520, 180], "font_size": 14, "text": "安全宣贯：事故案例警示"},
            {"id": "p1-ft--t", "type": "text", "frame": [48, 672, 900, 24], "font_size": 11, "text": "来源：内部整理"},
        ],
    }


def _oracle_segments_intersect(
    a1: tuple[float, float], a2: tuple[float, float],
    b1: tuple[float, float], b2: tuple[float, float],
    margin: float = 0.08,
) -> tuple[float, float] | None:
    """Independent parametric linear-algebra oracle for 2D segment interior intersection."""
    r = (a2[0] - a1[0], a2[1] - a1[1])
    s = (b2[0] - b1[0], b2[1] - b1[1])
    rxs = r[0] * s[1] - r[1] * s[0]
    if abs(rxs) < 1e-6:
        return None
    qp = (b1[0] - a1[0], b1[1] - a1[1])
    t = (qp[0] * s[1] - qp[1] * s[0]) / rxs
    u = (qp[0] * r[1] - qp[1] * r[0]) / rxs
    if margin < t < 1.0 - margin and margin < u < 1.0 - margin:
        return (a1[0] + t * r[0], a1[1] + t * r[1])
    return None


def _oracle_isosceles_apex(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """Independent reference oracle: pick vertex minimizing |leg1 - leg2|."""
    def _d(p: tuple[float, float], q: tuple[float, float]) -> float:
        return math.hypot(p[0] - q[0], p[1] - q[1])
    d01, d12, d20 = _d(pts[0], pts[1]), _d(pts[1], pts[2]), _d(pts[2], pts[0])
    scores = [
        (abs(d01 - d20) * 100.0 + d12 * 0.01, 0),
        (abs(d01 - d12) * 100.0 + d20 * 0.01, 1),
        (abs(d12 - d20) * 100.0 + d01 * 0.01, 2),
    ]
    return pts[min(scores)[1]]


def _run_checks(checks: list[tuple[str, bool]]) -> dict[str, Any]:
    passed = sum(1 for _, ok in checks if ok)
    failed = [name for name, ok in checks if not ok]
    return {
        "pass_rate": round(passed / max(1, len(checks)), 4),
        "passed": passed,
        "total": len(checks),
        "failed": failed,
    }


def dim_smoke(_std: dict) -> dict[str, Any]:
    sc = _sample_scene()
    r1 = pvf.analyze_scene_point_vector_field(sc)
    r2 = sg.analyze_scene_saliency(sc)
    r3 = pvf.inspect_svg_vector_sanity(_DUAL_ARROW_SVG)
    return _run_checks([
        ("pvf_scene_runs", not r1.get("skipped") and r1["node_count"] >= 3),
        ("saliency_v3_embeds_pvf", r2["schema_version"] == "3.0" and isinstance(r2.get("point_vector_field"), dict)),
        ("svg_sanity_runs", r3.get("checked") is True and r3["explicit_vectors"] >= 2),
    ])


def dim_unit(_std: dict) -> dict[str, Any]:
    # 2x2 checkerboard A vs B flip + Pyramid + Venn3 + Causal Inversion + Backwards arrows
    n_a = [
        pvf.PointNode("tl", "左上说明", 70, 118, 605, 365, modality="text"),
        pvf.PointNode("tr", "右上图", 675, 118, 1210, 365, modality="chart"),
        pvf.PointNode("bl", "左下图", 70, 400, 605, 645, modality="chart"),
        pvf.PointNode("br", "右下说明", 675, 400, 1210, 645, modality="text"),
    ]
    ra = pvf.solve_point_vector_field(n_a, [], check_intent_gravity=False)
    n_b = [
        pvf.PointNode("tl", "左上说明", 70, 118, 605, 365, modality="text", meta={"full_text": "见左下图：9月高峰"}),
        pvf.PointNode("tr", "右上图", 675, 118, 1210, 365, modality="chart"),
        pvf.PointNode("bl", "左下图", 70, 400, 605, 645, modality="chart"),
        pvf.PointNode("br", "右下说明", 675, 400, 1210, 645, modality="text"),
    ]
    rb = pvf.solve_point_vector_field(n_b, [], check_intent_gravity=False)
    order_b = [x.split(":")[1].split("(")[0] for x in rb["priority_chain"]]

    # Causal inversion: goal -> case arrow
    hub = pvf.PointNode("g", "核心目标", 445, 140, 835, 580, modality="hub", contrast_pop=0.6, meta={"full_text": "工作小组宣传目标与行动方案"})
    c1 = pvf.PointNode("c1", "宝马案例", 50, 150, 370, 280, modality="diagram_node", meta={"full_text": "宝马案例实测"})
    c2 = pvf.PointNode("c2", "失款事故", 910, 150, 1230, 280, modality="diagram_node", meta={"full_text": "财务入侵失款事故案例"})
    rc_bad = pvf.solve_point_vector_field([hub, c1, c2], [pvf.VectorEdge("g", "c1", 445, 220, 370, 220, "explicit", "arrow")])
    rc_good = pvf.solve_point_vector_field([hub, c1, c2], [pvf.VectorEdge("c1", "g", 370, 220, 445, 220, "explicit", "arrow")])

    return _run_checks([
        ("2x2_a_crossing", "PV_DARKLINE_X_CROSSING" in {d["code"] for d in ra["diagnostics"]}),
        ("2x2_b_flips_bl_before_tr", order_b.index("bl") < order_b.index("tr")),
        ("causal_inversion_caught", "PV_CAUSAL_VECTOR_INVERSION" in {d["code"] for d in rc_bad["diagnostics"]}),
        ("causal_convergent_clean", "PV_CAUSAL_VECTOR_INVERSION" not in {d["code"] for d in rc_good["diagnostics"]}),
        ("backwards_arrow_caught", pvf.inspect_svg_vector_sanity(_BACKWARDS_CYCLE_SVG)["errors"][0]["code"] == "PV_EXPLICIT_VS_IMPLICIT_DIRECTION_CONFLICT"),
        ("static_hex_warned", pvf.inspect_svg_vector_sanity(_HEX_STATIC_SVG)["warnings"][0]["code"] == "PV_STATIC_HEXAGON_NO_FLOW"),
    ])


def dim_integration(_std: dict) -> dict[str, Any]:
    parsed = sg.parse_svg_cognitive_structure(_DUAL_ARROW_SVG)
    gov_bad = pzp.inspect_svg_governance(_BACKWARDS_CYCLE_SVG, slot_width=1180, slot_height=250)
    off_center = {
        "background": "#FFFFFF",
        "elements": [
            {"id": "tl--card", "type": "rect", "frame": [50, 140, 320, 160], "fill": "#0077C8"},
            {"id": "br--card", "type": "rect", "frame": [880, 440, 320, 160], "fill": "#F3F4F6"},
        ],
    }
    sal = sg.analyze_scene_saliency(off_center, page_meta={"gaze_pattern": {"mode": "radial_focus", "entry_anchor": "center"}})
    return _run_checks([
        ("ssot_svg_parser_agrees", parsed["arrows_count"] >= 2 and parsed["flow_type"] == "bilateral_symmetric"),
        ("check_svg_blocks_backwards", gov_bad["valid"] is False and gov_bad["vector_error_count"] >= 1),
        ("gaze_ir_dual_graph_bridge", sal["point_vector_field"]["intent_alignment"]["status"] == "MISMATCH"),
    ])


def dim_system(_std: dict) -> dict[str, Any]:
    # Evaluate on real compiled scene JSONs in repository/case-handoff if present, else synthetic multi-scene pack
    checks: list[tuple[str, bool]] = []
    v10_s11 = ROOT / "case-handoff" / "party-it-ai-group-v1" / "v10_digital_employee" / "built" / "layout" / "11_p9-incentive-measures.scene.json"
    v10_s8 = ROOT / "case-handoff" / "party-it-ai-group-v1" / "v10_digital_employee" / "built" / "layout" / "08_p8-ai-double-edged.scene.json"
    if v10_s11.is_file():
        sc11 = json.loads(v10_s11.read_text(encoding="utf-8-sig"))
        r11 = pvf.analyze_scene_point_vector_field(sc11)
        checks.append(("v10_s11_radial_hub_clean", r11["anchor_mode"] == "radial_hub" and not r11["diagnostics"]))
    if v10_s8.is_file():
        sc8 = json.loads(v10_s8.read_text(encoding="utf-8-sig"))
        r8 = pvf.analyze_scene_point_vector_field(sc8)
        checks.append(("v10_s8_head_heavy_caught", "PV_INTENT_VISUAL_GRAVITY_MISMATCH" in {d["code"] for d in r8["diagnostics"]}))
    if not checks:
        sc = _sample_scene()
        r = pvf.analyze_scene_point_vector_field(sc)
        checks.append(("synthetic_system_ok", not r.get("skipped")))
    return _run_checks(checks)


def dim_regression(_std: dict) -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_point_vector_field.py", "tests/test_wave2_saliency_gate.py", "-q"],
        cwd=str(ROOT / "project"),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=90,
    )
    return {"pass_rate": 1.0 if proc.returncode == 0 else 0.0, "returncode": proc.returncode, "tail": proc.stdout[-300:]}


def dim_numerical_precision(_std: dict) -> dict[str, Any]:
    # Exact intersection of (0,0)-(100,100) and (0,100)-(100,0) = (50,50)
    pt = pvf._segments_intersect((0.0, 0.0), (100.0, 100.0), (0.0, 100.0), (100.0, 0.0))
    ok_int = pt is not None and abs(pt[0] - 50.0) <= 1e-9 and abs(pt[1] - 50.0) <= 1e-9
    # Exact wide triangle apex: (0,362) with base (36,336)-(36,388)
    cls = pvf.classify_svg_polygon([(0.0, 362.0), (36.0, 336.0), (36.0, 388.0)])
    ok_apex = cls["kind"] == "triangle_arrow" and cls["tip"] == (0.0, 362.0) and abs(cls["tail"][0] - 36.0) <= 1e-9
    # Exact reading potential Phi(0, 0) == 0.0, Phi(1280, 720) == 1.0
    p0 = pvf.PointNode("p0", "a", 0.0, 0.0, 10.0, 10.0)
    p1 = pvf.PointNode("p1", "b", 1280.0, 720.0, 1290.0, 730.0)
    ok_phi = abs(p0.reading_potential - 0.0) <= 1e-9 and abs(p1.reading_potential - 1.0) <= 1e-9
    return _run_checks([("intersect_exact", ok_int), ("wide_apex_exact", ok_apex), ("phi_exact", ok_phi)])


def dim_boundary_extreme(_std: dict) -> dict[str, Any]:
    r_empty = pvf.solve_point_vector_field([], [])
    r_one = pvf.solve_point_vector_field([pvf.PointNode("only", "one", 100, 200, 300, 320)], [])
    # Dense 50-node grid must complete without crash
    dense = [
        pvf.PointNode(f"d{i}", f"块{i}", 60 + (i % 10) * 115, 130 + (i // 10) * 95, 155 + (i % 10) * 115, 205 + (i // 10) * 95)
        for i in range(50)
    ]
    r_dense = pvf.solve_point_vector_field(dense, [], check_intent_gravity=False)
    # Collinear / zero-length segments
    col_none = pvf._segments_intersect((0, 0), (10, 0), (5, 0), (15, 0)) is None
    zero_clip = pvf._clip_segment_to_boxes(pvf.PointNode("a", "a", 10, 10, 20, 20), pvf.PointNode("b", "b", 10, 10, 20, 20))
    return _run_checks([
        ("empty_nodes", r_empty["node_count"] == 0),
        ("singleton_node", r_one["node_count"] == 1 and r_one["anchor_id"] == "only"),
        ("dense_50_nodes", r_dense["node_count"] == 50),
        ("collinear_none", col_none),
        ("coincident_clip_finite", all(math.isfinite(v) for v in zero_clip)),
    ])


def dim_special_values(_std: dict) -> dict[str, Any]:
    ok_ord = (
        pvf._parse_ordinal("① 核心") == 1
        and pvf._parse_ordinal("三、落地") == 3
        and pvf._parse_ordinal("04 战功") == 4
        and pvf._parse_ordinal("端二") == 2
        and pvf._parse_ordinal("🚀 Emoji无序") is None
        and pvf._parse_ordinal("") is None
    )
    ok_hex = (
        pvf._parse_hex_rgb("#0077C8") == (0, 119, 200)
        and pvf._parse_hex_rgb(None) is None
        and pvf._parse_hex_rgb("not-a-color") is None
    )
    ok_flt = (
        pvf._parse_float("12.5px") == 12.5
        and pvf._parse_float(None, 7.0) == 7.0
        and pvf._parse_float("NaN", 3.0) == 3.0
    )
    # Malformed SVG XML handled safely
    bad_svg = pvf.inspect_svg_vector_sanity("<svg><unclosed")
    return _run_checks([("ordinals_cjk_emoji", ok_ord), ("hex_specials", ok_hex), ("float_specials", ok_flt), ("malformed_svg_safe", bad_svg["checked"] is False)])


def dim_numerical_stability(_std: dict) -> dict[str, Any]:
    # Perturbing coordinates by +/- 0.5px must not flip anchor or diagnostics
    base = pvf.analyze_scene_point_vector_field(_sample_scene())
    rng = random.Random(42)
    stable = True
    for _ in range(15):
        sc = _sample_scene()
        for el in sc["elements"]:
            fr = el["frame"]
            el["frame"] = [fr[0] + rng.uniform(-0.5, 0.5), fr[1] + rng.uniform(-0.5, 0.5), fr[2], fr[3]]
        res = pvf.analyze_scene_point_vector_field(sc)
        if res["anchor_id"] != base["anchor_id"] or res["anchor_mode"] != base["anchor_mode"]:
            stable = False
            break
    return _run_checks([("jitter_invariant", stable)])


def dim_differential(_std: dict) -> dict[str, Any]:
    rng = random.Random(20261231)
    mismatches = 0
    # 500 random 2D segment intersection pairs vs independent linear-algebra oracle
    for _ in range(500):
        a1 = (rng.uniform(0, 1280), rng.uniform(0, 720))
        a2 = (rng.uniform(0, 1280), rng.uniform(0, 720))
        b1 = (rng.uniform(0, 1280), rng.uniform(0, 720))
        b2 = (rng.uniform(0, 1280), rng.uniform(0, 720))
        got = pvf._segments_intersect(a1, a2, b1, b2)
        exp = _oracle_segments_intersect(a1, a2, b1, b2)
        if (got is None) != (exp is None):
            mismatches += 1
        elif got is not None and exp is not None:
            if math.hypot(got[0] - exp[0], got[1] - exp[1]) > 1e-6:
                mismatches += 1
    # 200 random rotated isosceles triangles vs independent apex oracle
    for _ in range(200):
        cx, cy = rng.uniform(100, 1100), rng.uniform(100, 600)
        ang = rng.uniform(0, math.tau)
        h_len = rng.uniform(10, 45)
        b_half = rng.uniform(6, 30)
        tip = (cx + math.cos(ang) * h_len, cy + math.sin(ang) * h_len)
        px, py = -math.sin(ang), math.cos(ang)
        p1 = (cx + px * b_half, cy + py * b_half)
        p2 = (cx - px * b_half, cy - py * b_half)
        pts = [tip, p1, p2]
        rng.shuffle(pts)
        got_cls = pvf.classify_svg_polygon(pts)
        exp_tip = _oracle_isosceles_apex(pts)
        if got_cls.get("kind") != "triangle_arrow" or math.hypot(got_cls["tip"][0] - exp_tip[0], got_cls["tip"][1] - exp_tip[1]) > 1e-6:
            mismatches += 1
    return {"mismatch_count": mismatches, "total_trials": 700}


def dim_performance_benchmark(std: dict) -> dict[str, Any]:
    budgets = std.get("performance_budgets") or {}
    sc = _sample_scene()
    t_scene, t_svg = [], []
    for _ in range(40):
        t0 = time.perf_counter()
        pvf.analyze_scene_point_vector_field(sc)
        t_scene.append((time.perf_counter() - t0) * 1000.0)
        t1 = time.perf_counter()
        pvf.inspect_svg_vector_sanity(_BACKWARDS_CYCLE_SVG)
        t_svg.append((time.perf_counter() - t1) * 1000.0)
    p95_scene = sorted(t_scene)[int(len(t_scene) * 0.95)]
    p95_svg = sorted(t_svg)[int(len(t_svg) * 0.95)]
    return _run_checks([
        ("solve_slide_p95_budget", p95_scene <= float(budgets.get("solve_slide_p95_ms_max", 25.0))),
        ("svg_sanity_p95_budget", p95_svg <= float(budgets.get("svg_sanity_p95_ms_max", 15.0))),
    ]) | {"p95_scene_ms": round(p95_scene, 3), "p95_svg_ms": round(p95_svg, 3)}


def dim_soak_stability(_std: dict) -> dict[str, Any]:
    sc = _sample_scene()
    tracemalloc.start()
    _, peak0 = tracemalloc.get_traced_memory()
    first = json.dumps(pvf.analyze_scene_point_vector_field(sc), sort_keys=True, ensure_ascii=False)
    same = True
    for _ in range(200):
        cur = json.dumps(pvf.analyze_scene_point_vector_field(sc), sort_keys=True, ensure_ascii=False)
        if cur != first:
            same = False
            break
    cur_mem, peak1 = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    growth_mb = (peak1 - peak0) / (1024.0 * 1024.0)
    return _run_checks([("zero_state_drift", same), ("bounded_mem_15mb", growth_mb <= 15.0)]) | {"growth_mb": round(growth_mb, 3)}


def dim_fault_injection(_std: dict) -> dict[str, Any]:
    r_none = pvf.analyze_scene_point_vector_field({})
    r_bad_els = pvf.analyze_scene_point_vector_field({"elements": ["bad", None, {"id": "x", "frame": [1, 2]}]})
    r_cover = pvf.analyze_scene_point_vector_field(_sample_scene(), page_meta={"page_role": "cover"})
    r_bad_svg = pvf.extract_svg_point_vector_primitives("not xml")
    return _run_checks([
        ("empty_dict_safe", r_none["node_count"] == 0),
        ("malformed_elements_safe", r_bad_els["node_count"] == 0),
        ("non_content_skipped", r_cover.get("skipped") is True),
        ("bad_svg_safe", r_bad_svg == ([], [], [])),
    ])


def dim_reproducibility(_std: dict) -> dict[str, Any]:
    code = (
        "import json, hashlib, sys; "
        f"sys.path.insert(0, r'{SHARED_SCRIPTS}'); "
        "import point_vector_field as pvf; "
        f"r = pvf.inspect_svg_vector_sanity({repr(_BACKWARDS_CYCLE_SVG)}); "
        "print(hashlib.sha256(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()).hexdigest())"
    )
    hashes = []
    for seed in ("1", "42", "99991"):
        env = {**os.environ, "PYTHONHASHSEED": seed}
        p = subprocess.run([sys.executable, "-c", code], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env, timeout=30)
        hashes.append(p.stdout.strip())
    return _run_checks([("cross_hashseed_identical", len(set(hashes)) == 1 and len(hashes[0]) == 64)])


def MUTATION_PROBE() -> None:
    """High-sensitivity assertion probe targeting all ub_mode.target_functions."""
    # _parse_hex_rgb (both modules)
    assert pvf._parse_hex_rgb("#0077C8") == (0, 119, 200)
    assert pvf._parse_hex_rgb("1D4263") == (29, 66, 99)
    assert pvf._parse_hex_rgb("none") is None
    assert pvf._parse_hex_rgb(123) is None
    assert sg._parse_hex_rgb("#CB333B") == (203, 51, 59)
    assert sg._parse_hex_rgb(None) is None
    assert sg._parse_hex_rgb("xyz") is None

    # _parse_float
    assert pvf._parse_float("42.5px") == 42.5
    assert pvf._parse_float("-3.2") == -3.2
    assert pvf._parse_float(None, 9.0) == 9.0
    assert pvf._parse_float("abc", 5.0) == 5.0

    # _point_in_box (cover both lower & upper pad boundaries)
    assert pvf._point_in_box(50.0, 50.0, 10.0, 10.0, 100.0, 100.0, pad=0.0) is True
    assert pvf._point_in_box(10.0, 10.0, 10.0, 10.0, 100.0, 100.0, pad=0.0) is True
    assert pvf._point_in_box(100.0, 100.0, 10.0, 10.0, 100.0, 100.0, pad=0.0) is True
    assert pvf._point_in_box(5.0, 50.0, 10.0, 10.0, 100.0, 100.0, pad=8.0) is True
    assert pvf._point_in_box(1.0, 50.0, 10.0, 10.0, 100.0, 100.0, pad=8.0) is False
    assert pvf._point_in_box(50.0, 5.0, 10.0, 10.0, 100.0, 100.0, pad=8.0) is True
    assert pvf._point_in_box(50.0, 1.0, 10.0, 10.0, 100.0, 100.0, pad=8.0) is False
    assert pvf._point_in_box(109.0, 50.0, 10.0, 10.0, 100.0, 100.0, pad=8.0) is False
    assert pvf._point_in_box(108.0, 50.0, 10.0, 10.0, 100.0, 100.0, pad=8.0) is True

    # _nearest_node
    n1 = pvf.PointNode("n1", "A", 0.0, 0.0, 100.0, 100.0)
    n2 = pvf.PointNode("n2", "B", 300.0, 0.0, 400.0, 100.0)
    assert pvf._nearest_node(110.0, 50.0, [n1, n2], max_dist=50.0) is n1
    assert pvf._nearest_node(280.0, 50.0, [n1, n2], max_dist=50.0) is n2
    assert pvf._nearest_node(200.0, 50.0, [n1, n2], max_dist=20.0) is None
    assert pvf._nearest_node(150.0, 50.0, [n1, n2], max_dist=50.0) is n1

    # _segments_intersect
    ix = pvf._segments_intersect((0.0, 0.0), (100.0, 100.0), (0.0, 100.0), (100.0, 0.0))
    assert ix is not None and abs(ix[0] - 50.0) < 1e-6 and abs(ix[1] - 50.0) < 1e-6
    assert pvf._segments_intersect((0.0, 0.0), (100.0, 0.0), (0.0, 10.0), (100.0, 10.0)) is None
    assert pvf._segments_intersect((0.0, 0.0), (100.0, 0.0), (200.0, -10.0), (200.0, 10.0)) is None
    assert pvf._segments_intersect((0.0, 0.0), (100.0, 0.0), (2.0, -10.0), (2.0, 10.0), margin=0.08) is None

    # _clip_segment_to_boxes (horizontal, vertical, diagonal, circular, overlapping)
    c_rect = pvf._clip_segment_to_boxes(n1, n2, pad=6.0)
    assert abs(c_rect[0] - 106.0) < 1e-4 and abs(c_rect[2] - 294.0) < 1e-4
    nv1 = pvf.PointNode("nv1", "V1", 0.0, 0.0, 200.0, 60.0)
    nv2 = pvf.PointNode("nv2", "V2", 0.0, 240.0, 200.0, 300.0)
    c_vert = pvf._clip_segment_to_boxes(nv1, nv2, pad=6.0)
    assert abs(c_vert[1] - 66.0) < 1e-4 and abs(c_vert[3] - 234.0) < 1e-4
    nd2 = pvf.PointNode("nd2", "D2", 300.0, 200.0, 400.0, 300.0)
    c_diag = pvf._clip_segment_to_boxes(n1, nd2, pad=6.0)
    assert 100.0 < c_diag[0] < 130.0 and 270.0 < c_diag[2] < 300.0
    nc1 = pvf.PointNode("c1", "C1", 0.0, 0.0, 80.0, 80.0, is_circle=True, radius=40.0)
    nc2 = pvf.PointNode("c2", "C2", 200.0, 0.0, 280.0, 80.0, is_circle=True, radius=40.0)
    c_circ = pvf._clip_segment_to_boxes(nc1, nc2, pad=5.0)
    assert abs(c_circ[0] - 85.0) < 1e-4 and abs(c_circ[2] - 195.0) < 1e-4
    c_same = pvf._clip_segment_to_boxes(n1, n1)
    assert c_same == (50.0, 50.0, 50.0, 50.0)
    n_close = pvf.PointNode("n3", "C", 60.0, 0.0, 160.0, 100.0)
    c_close = pvf._clip_segment_to_boxes(n1, n_close, pad=6.0)
    assert abs(c_close[0] - 60.8) < 1e-3 and abs(c_close[2] - 99.2) < 1e-3

    # _parse_ordinal (including non-ASCII non-digit char like '²' if matched or ASCII digit boundary)
    assert pvf._parse_ordinal("") is None
    assert pvf._parse_ordinal("01 痛点") == 1
    assert pvf._parse_ordinal("② 对标") == 2
    assert pvf._parse_ordinal("三、落地") == 3
    assert pvf._parse_ordinal("第二步") == 2
    assert pvf._parse_ordinal("端三") == 3
    assert pvf._parse_ordinal("案例二") == 2
    assert pvf._parse_ordinal("普通文本") is None

    # _node_semantic_role (including exact tie g_hits == e_hits == 1 -> goal_thesis!)
    assert pvf._node_semantic_role(pvf.PointNode("a", "工作小组宣传目标", 0, 0, 10, 10)) == "goal_thesis"
    assert pvf._node_semantic_role(pvf.PointNode("t", "目标含防翻墙", 0, 0, 10, 10)) == "goal_thesis"
    assert pvf._node_semantic_role(pvf.PointNode("b", "宝马案例失款事故", 0, 0, 10, 10)) == "evidence_case"
    assert pvf._node_semantic_role(pvf.PointNode("c", "普通模块介绍", 0, 0, 10, 10)) == "neutral"

    # _is_chrome_block (exact y0==635, y1==655 footer boundary + y1==116 header boundary)
    assert pvf._is_chrome_block("header", 200, 300) is True
    assert pvf._is_chrome_block("s01-hdr", 200, 300) is True
    assert pvf._is_chrome_block("h1", 200, 300) is True
    assert pvf._is_chrome_block("f2", 200, 300) is True
    assert pvf._is_chrome_block("body1", 20, 116.0) is True
    assert pvf._is_chrome_block("body1", 635.0, 655.0) is True
    assert pvf._is_chrome_block("body1", 634.0, 655.0) is False
    assert pvf._is_chrome_block("body1", 150, 400) is False

    # _element_text
    assert pvf._element_text({"text": " hello "}) == "hello"
    assert pvf._element_text({"runs": [{"text": "a"}, {"text": "b"}]}) == "ab"
    assert pvf._element_text({}) == ""

    # inspect_svg_vector_sanity
    assert pvf.inspect_svg_vector_sanity("bad")["checked"] is False
    s_bad = pvf.inspect_svg_vector_sanity(_BACKWARDS_CYCLE_SVG)
    assert s_bad["checked"] is True and len(s_bad["errors"]) == 1
    s_hex = pvf.inspect_svg_vector_sanity(_HEX_STATIC_SVG)
    assert s_hex["checked"] is True and len(s_hex["warnings"]) == 1
    s_ok = pvf.inspect_svg_vector_sanity(_DUAL_ARROW_SVG)
    assert s_ok["checked"] is True and s_ok["errors"] == [] and s_ok["warnings"] == []

    # saliency_gate._color_pop (exact sat=0.45 threshold + mid-sat + low-sat + dark neutral)
    pop_blue = sg._color_pop((0, 119, 200))
    pop_gray = sg._color_pop((230, 230, 230))
    pop_sat45 = sg._color_pop((200, 110, 110))   # sat = 90/200 = 0.45 exactly!
    pop_sat40 = sg._color_pop((200, 120, 120))   # sat = 80/200 = 0.40 < 0.45!
    assert abs(pop_blue - 0.6594) < 0.02
    assert pop_gray < 0.06
    assert pop_sat45 - pop_sat40 > 0.12
    assert sg._color_pop((0, 0, 0)) > 0.25
    # _estimate_svg_text_width (exact ASCII 127 vs 128 boundary)
    assert abs(sg._estimate_svg_text_width("汉A a", 10.0) - (10.2 + 6.8 + 3.0 + 5.6)) < 1e-6
    assert abs(sg._estimate_svg_text_width(chr(127), 10.0) - 5.6) < 1e-6
    assert abs(sg._estimate_svg_text_width(chr(128), 10.0) - 10.2) < 1e-6


def COVERAGE_RUNNER() -> None:
    MUTATION_PROBE()
    pvf.analyze_scene_point_vector_field(_sample_scene())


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
