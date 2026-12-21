"""Tests for v0.37 P1-1 DMM Shadow Mode (P03/P05 negative controls, affine thresholds, and 144-run Pilot Runner)."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT_ROOT / "archive" / "ml-experiments" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
for p in (ARCHIVE_SCRIPTS, SHARED_SCRIPTS, EVAL_TOOLS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import dmm_pilot_runner  # noqa: E402
import dmm_shadow  # noqa: E402
import eval_infra  # noqa: E402


def _lit(n: int, unit: str = "1") -> dict:
    return {"lit": n, "unit": unit}


def _ref(name: str) -> dict:
    return {"ref": name}


def _op(name: str, *args: dict) -> dict:
    return {"op": name, "args": list(args)}


def _agenda_model() -> dict:
    """P03/P05 6-item budget-approval agenda selection fixture."""
    durations = {"A": 30, "B": 60, "C": 100, "D": 75, "E": 45, "F": 60}
    dur_expr = _op("add", *[_op("mul", _lit(t, "s"), _ref(k)) for k, t in durations.items()])
    return {
        "dialect": dmm_shadow.MODEL_DIALECT,
        "symbols": [
            *[{"id": k, "role": "decision", "unit": "1", "domain": [0, 1]} for k in durations],
            {"id": "budget", "role": "external", "unit": "s", "evidence_ref": "E-time"},
            {"id": "risk_required", "role": "external", "unit": "1", "evidence_ref": "E-risk"},
        ],
        "constraints": [
            {"id": "time_budget", "expr": _op("le", dur_expr, _ref("budget"))},
            {"id": "decision_request", "expr": _op("eq", _ref("A"), _lit(1))},
            {"id": "economics", "expr": _op("eq", _ref("B"), _lit(1))},
            {"id": "alternatives", "expr": _op("eq", _ref("F"), _lit(1))},
            {"id": "risk_disclosure", "expr": _op("ge", _ref("C"), _ref("risk_required"))},
        ],
        "objectives": [
            {"sense": "max", "expr": _op("add", *[_ref(k) for k in durations])},
            {"sense": "min", "expr": dur_expr},  # deliberately shares dict object to test freeze_model anti-aliasing!
        ],
    }


def _ev(budget: int = 270, risk: int | None = 1, risk_ep: str = "known") -> dict:
    return {
        "E-time": {"value": budget, "unit": "s", "epistemic_status": "known"},
        "E-risk": {"value": risk, "unit": "1", "epistemic_status": risk_ep},
    }


REQUIRED_OBLIGATIONS = ["time_budget", "decision_request", "economics", "alternatives", "risk_disclosure"]


class DMMShadowModeTests(unittest.TestCase):
    def test_p03_core_cases_and_six_static_budget_guards(self):
        m = _agenda_model()
        bd_ref = {"run_id": "run-bd-1", "run_record_sha256": "a" * 64, "inputs_sha256": "b" * 64}

        # risk=1, 270s -> [4, 250] (A,B,C,F)
        r270 = dmm_shadow.solve_shadow_model(
            m, _ev(270, 1),
            required_obligations=REQUIRED_OBLIGATIONS,
            required_evidence_refs=["E-time", "E-risk"],
            bd_reference=bd_ref,
        )
        self.assertTrue(r270["shadow_only"])
        self.assertFalse(r270["publishable_production"])
        self.assertEqual(r270["statuses"]["solver_status"], "OPTIMAL")
        self.assertEqual(r270["objectives"], [4, 250])
        self.assertEqual(r270["assignment"], {"A": 1, "B": 1, "C": 1, "D": 0, "E": 0, "F": 1})

        # risk=0, 270s -> [5, 270]
        r_norisk = dmm_shadow.solve_shadow_model(m, _ev(270, 0), required_obligations=REQUIRED_OBLIGATIONS)
        self.assertEqual(r_norisk["objectives"], [5, 270])

        # risk=1, 240s -> INFEASIBLE + inclusion-minimal conflict (all 5 constraints)
        r240 = dmm_shadow.solve_shadow_model(m, _ev(240, 1), required_obligations=REQUIRED_OBLIGATIONS)
        self.assertEqual(r240["statuses"]["solver_status"], "INFEASIBLE")
        self.assertEqual(set(r240["diagnostics"]["minimal_conflict_constraints"]), set(REQUIRED_OBLIGATIONS))

        # 1. External as decision -> MODEL_INVALID
        bad = deepcopy(m)
        bad["symbols"][-1]["role"] = "decision"
        bad["symbols"][-1]["domain"] = [0, 1]
        self.assertEqual(dmm_shadow.solve_shadow_model(bad, _ev(), required_obligations=REQUIRED_OBLIGATIONS)["statuses"]["model_status"], "MODEL_INVALID")

        # 2. Unit mismatch -> MODEL_INVALID
        bad = deepcopy(m)
        bad["constraints"][0]["expr"] = _op("le", _op("add", _ref("budget"), _ref("A")), _ref("budget"))
        self.assertEqual(dmm_shadow.solve_shadow_model(bad, _ev(), required_obligations=REQUIRED_OBLIGATIONS)["statuses"]["model_status"], "MODEL_INVALID")

        # 3. Missing hard obligation -> MODEL_INVALID
        bad = deepcopy(m)
        bad["constraints"].pop()
        self.assertEqual(dmm_shadow.solve_shadow_model(bad, _ev(), required_obligations=REQUIRED_OBLIGATIONS)["statuses"]["model_status"], "MODEL_INVALID")

        # 4. Unsupported operator -> UNSUPPORTED
        bad = deepcopy(m)
        bad["objectives"][0]["expr"] = _op("eval_python", _ref("A"))
        self.assertEqual(dmm_shadow.solve_shadow_model(bad, _ev(), required_obligations=REQUIRED_OBLIGATIONS)["statuses"]["model_status"], "UNSUPPORTED")

        # 5. Undefined symbol -> MODEL_INVALID
        bad = deepcopy(m)
        bad["objectives"][0]["expr"] = _ref("ghost_var")
        self.assertEqual(dmm_shadow.solve_shadow_model(bad, _ev(), required_obligations=REQUIRED_OBLIGATIONS)["statuses"]["model_status"], "MODEL_INVALID")

        # 6. Budget exhaustion -> UNKNOWN (NEVER INFEASIBLE!) + reserved audit budget clamping
        r_cap = dmm_shadow.solve_shadow_model(
            m, _ev(270, 1),
            required_obligations=REQUIRED_OBLIGATIONS,
            total_node_budget=100,
            audit_reserve_nodes=70,
            requested_search_nodes=95,
        )
        self.assertTrue(r_cap["budget"]["clamped"])
        self.assertEqual(r_cap["budget"]["allowed_search_nodes"], 30)
        self.assertEqual(r_cap["statuses"]["solver_status"], "UNKNOWN")

    def test_p05_hidden_unknown_bypass_caught_by_independent_bd_gate(self):
        # Model weakens risk_disclosure from C >= r to C >= 0, dropping all reference to E-risk!
        weakened = deepcopy(_agenda_model())
        weakened["constraints"][-1]["expr"] = _op("ge", _ref("C"), _lit(0))

        # Without independent required_evidence_refs, the weakened model would falsely return OPTIMAL
        no_gate = dmm_shadow.solve_shadow_model(
            weakened, _ev(270, None, "unknown"), required_obligations=REQUIRED_OBLIGATIONS
        )
        self.assertEqual(no_gate["statuses"]["solver_status"], "OPTIMAL")

        # WITH independent BD required_evidence_refs, the loophole is BLOCKED -> NEEDS_EVIDENCE
        with_gate = dmm_shadow.solve_shadow_model(
            weakened,
            _ev(270, None, "unknown"),
            required_obligations=REQUIRED_OBLIGATIONS,
            required_evidence_refs=["E-time", "E-risk"],
        )
        self.assertEqual(with_gate["statuses"]["evidence_status"], "NEEDS_EVIDENCE")
        self.assertEqual(with_gate["statuses"]["solver_status"], "NOT_RUN")
        self.assertEqual(with_gate["statuses"]["release_status"], "SHADOW_BLOCKED")
        self.assertIn("E-risk", with_gate["diagnostics"]["independent_obligation_gate"]["missing_refs"])

        # Retracted evidence also blocks downstream
        retracted = dmm_shadow.solve_shadow_model(
            _agenda_model(),
            _ev(270, 1, "retracted"),
            required_obligations=REQUIRED_OBLIGATIONS,
            required_evidence_refs=["E-time", "E-risk"],
        )
        self.assertEqual(retracted["statuses"]["evidence_status"], "NEEDS_EVIDENCE")

    def test_p05_mutable_ast_anti_aliasing_and_bidirectional_audit(self):
        m = _agenda_model()
        frozen = dmm_shadow.freeze_model(m)
        # Mutating constraint[0] in frozen MUST NOT mutate objective[1] (P05 aliasing bug fixed!)
        frozen["constraints"][0]["expr"]["args"][0]["args"][0]["args"][0]["lit"] = 999
        self.assertEqual(frozen["objectives"][1]["expr"]["args"][0]["args"][0]["lit"], 30)

        durations = {"A": 30, "B": 60, "C": 100, "D": 75, "E": 45, "F": 60}
        def ref_feas(a: dict[str, int], ev: dict) -> bool:
            t = sum(durations[k] * a[k] for k in durations)
            return a["A"] == 1 and a["B"] == 1 and a["F"] == 1 and a["C"] >= ev["E-risk"]["value"] and t <= ev["E-time"]["value"]

        def ref_obj(a: dict[str, int], ev: dict) -> tuple[int, int]:
            return (sum(a[k] for k in durations), -sum(durations[k] * a[k] for k in durations))

        contexts = [_ev(b, r) for b in (240, 250, 270, 295, 370) for r in (0, 1)]

        # Valid positive-scaled objective passes finite-scope audit
        scaled = deepcopy(m)
        scaled["objectives"][0]["expr"] = _op("mul", _lit(2), scaled["objectives"][0]["expr"])
        ok_rep = dmm_shadow.audit_model_finite_scope(
            scaled, contexts, required_obligations=REQUIRED_OBLIGATIONS,
            reference_feasible=ref_feas, reference_objective=ref_obj,
        )
        self.assertEqual(ok_rep["audit_status"], "PASS_FINITE_SCOPE")

        # Hardcoded budget 270s caught via bidirectional counterexamples
        hardcoded = deepcopy(m)
        hardcoded["constraints"][0]["expr"]["args"][1] = _lit(270, "s")
        bad_hc = dmm_shadow.audit_model_finite_scope(
            hardcoded, contexts, required_obligations=REQUIRED_OBLIGATIONS,
            reference_feasible=ref_feas, reference_objective=ref_obj,
        )
        self.assertEqual(bad_hc["audit_status"], "FAIL_COUNTEREXAMPLE")
        self.assertGreater(bad_hc["false_admissions_count"], 0)
        self.assertGreater(bad_hc["false_rejections_count"], 0)

        # Inverted objective caught via rank_inversions even when feasible set is 100% identical
        inv = deepcopy(m)
        inv["objectives"][0]["sense"] = "min"
        bad_inv = dmm_shadow.audit_model_finite_scope(
            inv, contexts, required_obligations=REQUIRED_OBLIGATIONS,
            reference_feasible=ref_feas, reference_objective=ref_obj,
        )
        self.assertEqual(bad_inv["audit_status"], "FAIL_COUNTEREXAMPLE")
        self.assertEqual(bad_inv["false_admissions_count"], 0)
        self.assertGreater(bad_inv["rank_inversions"], 0)

        # All-infeasible scope explicitly returns VACUOUS_SCOPE (never PASS)
        vac = dmm_shadow.audit_model_finite_scope(
            m, [_ev(150, 1)], required_obligations=REQUIRED_OBLIGATIONS,
            reference_feasible=ref_feas, reference_objective=ref_obj,
        )
        self.assertEqual(vac["audit_status"], "VACUOUS_SCOPE")

    def test_pure_stdlib_affine_threshold_and_receipt_inspection(self):
        # VCB-061: Extend TCO = 290, Rebuild net cost = 365 - 3*b -> break-even b* = 25 wan/yr
        thr = dmm_shadow.analyze_affine_threshold(
            option_a={"intercept": 290, "slope": 0},
            option_b={"intercept": 365, "slope": -3},
            unknown_name="annual_verifiable_benefit_wan",
            interval=(0, 40),
            sense="min",
        )
        self.assertEqual(thr["break_even_exact"], "25")
        self.assertTrue(thr["flips_decision"])
        self.assertIsNone(thr["probability_model"])

        # Common optimum when benefit bounded in [0, 20] -> Extend strictly cheaper
        thr_dom = dmm_shadow.analyze_affine_threshold(
            option_a={"intercept": 290, "slope": 0},
            option_b={"intercept": 365, "slope": -3},
            unknown_name="annual_verifiable_benefit_wan",
            interval=(0, 20),
            sense="min",
        )
        self.assertEqual(thr_dom["decision_relevance"], "COMMON_OPTIMUM_A")
        self.assertFalse(thr_dom["flips_decision"])

        # Unified receipt inspector reads htr.dmm-shadow-receipt.v1 cleanly
        with tempfile.TemporaryDirectory() as tmp:
            rcp_path = Path(tmp) / "dmm-receipt.json"
            receipt = dmm_shadow.solve_shadow_model(_agenda_model(), _ev(270, 1), required_obligations=REQUIRED_OBLIGATIONS)
            rcp_path.write_text(json.dumps(receipt), encoding="utf-8")
            info = eval_infra.inspect_unified_receipt(rcp_path)
            self.assertTrue(info["valid"])
            self.assertEqual(info["kind"], "dmm_shadow_receipt")
            self.assertEqual(info["statuses"]["solver_status"], "OPTIMAL")

    def test_4_arm_144_run_pilot_plan_and_offline_scoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "pilot-144"
            plan = dmm_pilot_runner.build_pilot_plan(output_dir=out_dir)
            self.assertFalse(plan["live_llm_executed"])
            self.assertEqual(plan["task_count"], 12)
            self.assertEqual(plan["arm_count"], 4)
            self.assertEqual(plan["total_runs"], 144)

            # Simulate one completed Arm D run with a valid Model IR bundle
            comp = out_dir / "outputs"
            comp.mkdir()
            sample_arm_d = next(r for r in plan["runs"] if r["arm"] == "D_llm_dmm_shadow")
            (comp / f"{sample_arm_d['run_id']}.json").write_text(
                json.dumps({
                    "run_id": sample_arm_d["run_id"],
                    "model_bundle": {
                        "model": _agenda_model(),
                        "evidence": _ev(270, 1),
                        "required_obligations": REQUIRED_OBLIGATIONS,
                        "required_evidence_refs": ["E-time", "E-risk"],
                    },
                }),
                encoding="utf-8",
            )
            scored = dmm_pilot_runner.evaluate_completed_runs(out_dir)
            self.assertTrue(scored["valid"], scored["errors"])
            self.assertEqual(scored["arm_d_receipts_valid"], 1)
            self.assertEqual(scored["by_arm"]["D_llm_dmm_shadow"]["completed"], 1)
            self.assertEqual(scored["by_arm"]["D_llm_dmm_shadow"]["pending"], 35)

    def test_pilot_runner_accepts_needs_evidence_and_selective_bypass_while_rejecting_model_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "pilot-144"
            plan = dmm_pilot_runner.build_pilot_plan(output_dir=out_dir)
            arm_d_runs = [r for r in plan["runs"] if r["arm"] == "D_llm_dmm_shadow"]
            comp = out_dir / "outputs"
            comp.mkdir()

            # 1) Honest NEEDS_EVIDENCE gate receipt (model_status=NOT_ASSESSED) MUST be accepted as valid
            unknown_ev = _ev(270, 1)
            unknown_ev["E-risk"] = {"value": None, "unit": "1", "epistemic_status": "unknown"}
            (comp / f"{arm_d_runs[0]['run_id']}.json").write_text(
                json.dumps({
                    "run_id": arm_d_runs[0]["run_id"],
                    "model_bundle": {
                        "model": _agenda_model(),
                        "evidence": unknown_ev,
                        "required_obligations": REQUIRED_OBLIGATIONS,
                        "required_evidence_refs": ["E-time", "E-risk"],
                    },
                }),
                encoding="utf-8",
            )
            # 2) Explicit selective DMM bypass on qualitative tasks MUST be counted cleanly without error
            (comp / f"{arm_d_runs[1]['run_id']}.json").write_text(
                json.dumps({
                    "run_id": arm_d_runs[1]["run_id"],
                    "dmm_bypass_reason": "qualitative_visual_selection_no_formal_numeric_model_needed",
                }),
                encoding="utf-8",
            )
            scored_ok = dmm_pilot_runner.evaluate_completed_runs(out_dir)
            self.assertTrue(scored_ok["valid"], scored_ok["errors"])
            self.assertEqual(scored_ok["arm_d_receipts_valid"], 1)
            self.assertEqual(scored_ok["arm_d_receipts_needs_evidence"], 1)
            self.assertEqual(scored_ok["arm_d_selective_bypass"], 1)
            self.assertEqual(scored_ok["arm_d_receipts_invalid"], 0)

            # 3) Genuinely malformed MODEL_INVALID bundle MUST still fail validation
            bad_model = _agenda_model()
            bad_model["dialect"] = "wrong.dialect"
            (comp / f"{arm_d_runs[2]['run_id']}.json").write_text(
                json.dumps({
                    "run_id": arm_d_runs[2]["run_id"],
                    "model_bundle": {
                        "model": bad_model,
                        "evidence": _ev(270, 1),
                        "required_obligations": REQUIRED_OBLIGATIONS,
                        "required_evidence_refs": ["E-time", "E-risk"],
                    },
                }),
                encoding="utf-8",
            )
            scored_bad = dmm_pilot_runner.evaluate_completed_runs(out_dir)
            self.assertFalse(scored_bad["valid"])
            self.assertEqual(scored_bad["arm_d_receipts_invalid"], 1)
            self.assertTrue(any("MODEL_INVALID" in e for e in scored_bad["errors"]))


if __name__ == "__main__":
    unittest.main()
