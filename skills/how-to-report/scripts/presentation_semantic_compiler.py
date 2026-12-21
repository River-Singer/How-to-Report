"""Visual Semantic Compiler (VSC) for How-to-Report (HTR v0.36.0+).

Implements the "Extensible Headroom + Deterministic Hard Fallback" architecture:
1. Kleene strong three-valued logic (True / False / Unknown -> None) for non-compensatory
   hard semantic feasibility gates (never silently treats Unknown as Pass).
2. Declarative asset registry (`visual-asset-registry.json`) and policy (`visual-policy.json`)
   with automatic runtime introspection fallback so adding or removing UI blocks / FT charts
   never breaks routing or compilation.
3. Extensible `audience_profile` and `bd_context` modulation slots with strict [-1, +1]
   polytope clamping, confidence shrinkage toward neutral baseline, and K1/K2-solved weights.
4. Scale-invariant Hierarchical Nested Logit (Log-Mean-Exp inclusive value) to eliminate
   Red Bus / Blue Bus (IIA) family dilution as visual asset libraries evolve.
5. M05 feature-error-box dominance certification (`certified_strict_dominance` / `author_discretion_tie`).
6. Graph-theoretic structural archetype audits for live `author.json` decks:
   - `swimlane_sparse_diagonal` (L>=3, S>=4, occupancy<0.35, strict_chain, P=0, R=0)
   - `house_pillars_generic_shell` (missing/buzzword foundation or sequential/IT-layer pillars)
   - `chart_misuse_advisory` (non-monotonic funnel or pie > 6 slices)
"""
from __future__ import annotations

from functools import lru_cache
import json
import math
from pathlib import Path
import re
from typing import Any

DESIGN_SYSTEM_DIR = Path(__file__).resolve().parents[1] / "assets" / "design-system"
REGISTRY_PATH = DESIGN_SYSTEM_DIR / "visual-asset-registry.json"
POLICY_PATH = DESIGN_SYSTEM_DIR / "visual-policy.json"

DEFAULT_PHI = [0.75, 0.70, 0.70, 0.70, 0.15]
DEFAULT_SCORING_MODEL = {
    "theta0": [1.8739, 0.8574, 0.8703, 0.7058, -1.1109],
    "W_context": [
        [0.0988, 0.2473, -0.3427, 0.4242, -0.1050],
        [-0.0405, -0.4651, 0.6839, -0.1542, -0.0651],
        [0.2516, 0.0622, 0.0906, -0.0163, -0.1849],
    ],
    "family_nested_tau": 0.5,
    "temperature": 1.0,
    "warn_penalty": 0.45,
    "m05_feature_error_b": 0.04,
    "series_consistency_bonus": 0.15,
    "audience_presets": {
        "neutral": {"time_pressure": 0.0, "audit_precision": 0.0, "risk_governance": 0.0},
        "executive_c_suite": {"time_pressure": 0.90, "audit_precision": -0.70, "risk_governance": 0.45},
        "it_finance_reviewer": {"time_pressure": -0.35, "audit_precision": 0.90, "risk_governance": 0.85},
        "technical_peer": {"time_pressure": -0.20, "audit_precision": 0.65, "risk_governance": 0.30},
        "cross_functional_alignment": {"time_pressure": 0.35, "audit_precision": 0.20, "risk_governance": 0.55},
    },
    "extended_dimension_projection": {
        "tabular_affinity": [0.0, 0.65, 0.15],
        "abstraction_preference": [0.45, -0.55, 0.0],
        "narrative_skepticism": [-0.15, 0.45, 0.60],
    },
}

_GENERIC_FOUNDATION_TERMS = (
    "组织保障", "文化底座", "文化保障", "基础支撑", "基础设施", "人才保障",
    "制度保障", "技术底座", "平台支撑", "通用底座", "organization", "culture",
    "foundation", "governance", "support",
)
_SEQUENTIAL_PILLAR_RE = re.compile(
    r"^(?:第?[一二三四五六七八九十\d]+[步阶段期]|step\s*\d+|phase\s*\d+|stage\s*\d+)",
    re.IGNORECASE,
)
_IT_LAYER_PILLAR_RE = re.compile(
    r"(?:接入层|展现层|展示层|应用层|服务层|业务层|中台层|数据层|存储层|基础设施层|物理层|"
    r"presentation\s*layer|application\s*layer|data\s*layer|infra(?:structure)?\s*layer)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# 1. Registry & Policy Loading + Dynamic Runtime Introspection Fallback
# ---------------------------------------------------------------------------

@lru_cache(maxsize=2)
def load_asset_registry(path: str | None = None) -> dict[str, Any]:
    target = Path(path) if path else REGISTRY_PATH
    if not target.is_file():
        return {"schema": "htr.visual-asset-registry.v1", "assets": [], "by_id": {}}
    data = json.loads(target.read_text(encoding="utf-8"))
    by_id = {a["id"]: a for a in data.get("assets", []) if isinstance(a, dict) and a.get("id")}
    data["by_id"] = by_id
    return data


@lru_cache(maxsize=2)
def load_visual_policy(path: str | None = None) -> dict[str, Any]:
    target = Path(path) if path else POLICY_PATH
    if not target.is_file():
        return {"schema": "htr.visual-policy.v1", "rules": [], "scoring_model": DEFAULT_SCORING_MODEL, "by_target": {}}
    data = json.loads(target.read_text(encoding="utf-8"))
    by_target: dict[str, list[dict[str, Any]]] = {}
    for rule in data.get("rules", []):
        for t in rule.get("targets", []):
            by_target.setdefault(t, []).append(rule)
    data["by_target"] = by_target
    data.setdefault("scoring_model", DEFAULT_SCORING_MODEL)
    return data


def clear_compiler_caches() -> None:
    load_asset_registry.cache_clear()
    load_visual_policy.cache_clear()


def _infer_family_from_id(asset_id: str, fallback_family: str = "") -> str:
    if fallback_family:
        return fallback_family
    low = asset_id.lower()
    if low.startswith("chart."):
        return "ft_chart"
    if low.startswith("design."):
        return "page_template"
    if any(k in low for k in ("swimlane", "step", "process", "sequence", "chevron", "state", "porter")):
        return "process_interaction"
    if any(k in low for k in ("house", "arch", "org", "tree", "mind", "pyramid", "onion", "hub", "entity", "capability")):
        return "structure_hierarchy"
    if any(k in low for k in ("compare", "matrix", "table", "bridge", "as_is", "multiples")):
        return "comparison_matrix"
    if any(k in low for k in ("form",)):
        return "verbatim_artifact"
    if any(k in low for k in ("triage", "fork", "decision", "fishbone", "cycle")):
        return "causal_decision"
    if any(k in low for k in ("gantt", "roadmap", "timeline")):
        return "schedule_plan"
    return "structural_utility"


def resolve_asset_profile(asset_id: str, *, fallback_family: str = "", registry: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return registry contract for an asset, or synthesize a safe neutral profile via introspection."""
    reg = registry if registry is not None else load_asset_registry()
    by_id = reg.get("by_id") or {}
    if asset_id in by_id:
        entry = by_id[asset_id]
        phi = entry.get("capability_phi")
        if not isinstance(phi, list) or len(phi) != 5:
            phi = list(DEFAULT_PHI)
        return {
            "id": asset_id,
            "family": entry.get("family") or _infer_family_from_id(asset_id, fallback_family),
            "tier": entry.get("tier") if entry.get("tier") is not None else 2,
            "relations": list(entry.get("relations") or []),
            "task": entry.get("task") or "general",
            "capability_phi": [float(v) for v in phi],
            "introspected": False,
        }
    # Dynamic introspection headroom: unknown newly added block/chart never fails
    relations: list[str] = []
    if asset_id.startswith("ui."):
        try:
            from presentation_ui_blocks import BLOCK_SEMANTICS
            sem = BLOCK_SEMANTICS.get(asset_id.removeprefix("ui."), {})
            if isinstance(sem.get("relations"), (list, tuple)):
                relations = [str(x) for x in sem["relations"]]
        except Exception:
            pass
    return {
        "id": asset_id,
        "family": _infer_family_from_id(asset_id, fallback_family),
        "tier": 2,
        "relations": relations,
        "task": "dynamic_asset",
        "capability_phi": list(DEFAULT_PHI),
        "introspected": True,
    }


# ---------------------------------------------------------------------------
# 2. Kleene Strong Three-Valued Logic Engine
# ---------------------------------------------------------------------------

def _is_finite_number(x: Any) -> bool:
    return type(x) in (int, float) and math.isfinite(x)


def kleene_eval(expr: dict[str, Any], features: dict[str, Any]) -> bool | None:
    """Evaluate predicate AST under Kleene strong 3-valued logic (True / False / None=Unknown)."""
    op = expr["op"]
    if op == "not":
        val = kleene_eval(expr["arg"], features)
        return None if val is None else (not val)
    if op in ("all", "any"):
        args = expr.get("args") or []
        if not args:
            raise ValueError("empty logical group in policy predicate")
        vals = [kleene_eval(arg, features) for arg in args]
        if op == "all":
            if False in vals:
                return False
            return None if None in vals else True
        if True in vals:
            return True
        return None if None in vals else False
    field = expr["field"]
    a = features.get(field)
    b = expr["value"]
    if a is None or b is None:
        return None
    if op == "eq":
        if type(b) is bool:
            return (a == b) if type(a) is bool else None
        if _is_finite_number(b):
            return (a == b) if _is_finite_number(a) else None
        return (a == b) if type(a) is type(b) else None
    if op == "in":
        if not isinstance(b, list):
            return None
        return any(type(a) is type(item) and a == item for item in b)
    if op in ("lt", "le", "gt", "ge"):
        if not (_is_finite_number(a) and _is_finite_number(b)):
            return None
        if op == "lt":
            return a < b
        if op == "le":
            return a <= b
        if op == "gt":
            return a > b
        return a >= b
    raise ValueError(f"unsupported predicate op: {op!r}")


def collect_missing_fields(expr: dict[str, Any], features: dict[str, Any]) -> list[str]:
    op = expr.get("op")
    if op == "not":
        return collect_missing_fields(expr["arg"], features)
    if op in ("all", "any"):
        out: list[str] = []
        for arg in expr.get("args") or []:
            for f in collect_missing_fields(arg, features):
                if f not in out:
                    out.append(f)
        return out
    field = expr.get("field")
    if field and features.get(field) is None:
        return [str(field)]
    return []


def evaluate_rule(rule: dict[str, Any], features: dict[str, Any]) -> str:
    val = kleene_eval(rule["predicate"], features)
    if val is None:
        return "not_assessable"
    kind = rule["kind"]
    if kind == "require":
        return "pass" if val else "block"
    if kind == "warn_when":
        return "warning" if val else "clear"
    if kind == "review_when":
        return "review" if val else "clear"
    raise ValueError(f"unknown rule kind: {kind!r}")


_INFER_VERBATIM_RE = re.compile(r"(?:申请表|表单模板|审批单|审批表|原样照搬|原样保留|飞书审批单|form_template|verbatim)", re.I)
_INFER_STATUS_RE = re.compile(r"(?:进度|状态|风险|卡点|延期|滞后|受控|阻塞|按期|完成率|待办|跟踪|tracker|status|progress|delay)", re.I)
_INFER_PARALLEL_CONCEPT_RE = re.compile(r"(?:四大文化|三大主题|核心文化|核心理念|核心维度|四个方面|三个维度|三问|核心内涵|主题解读|文化解读|并列要点|原则清单|pillars?|dimensions?)", re.I)
_INFER_HISTORY_RE = re.compile(r"(?:历年|发展历程|历史沿革|时间线|大事记|年度回顾|演进历程|历史回顾|history|chronolog|timeline)", re.I)
_INFER_IF_THEN_RE = re.compile(r"(?:分级分流|触发情形|条件分流|情形\s*[A-D]|if.+then|triage)", re.I)


def infer_routing_features(intent: str, data_shape: str = "", explicit_features: dict[str, Any] | None = None) -> dict[str, Any]:
    """Deterministically infer observable VSC routing features from natural slide intent.

    Only populates features with clear lexical evidence (preserving Kleene 3-valued `None`
    for genuinely unknown numeric/structural fields). Explicit caller features always override.
    """
    text = f"{intent or ''} {data_shape or ''}".strip()
    inferred: dict[str, Any] = {}
    if _INFER_VERBATIM_RE.search(text):
        inferred["verbatim_carrier"] = True
    if _INFER_IF_THEN_RE.search(text):
        inferred["is_conditional_triage"] = True
    has_status = bool(_INFER_STATUS_RE.search(text))
    has_parallel = bool(_INFER_PARALLEL_CONCEPT_RE.search(text))
    has_history = bool(_INFER_HISTORY_RE.search(text))
    if has_status:
        inferred["has_status_or_risk"] = True
    elif has_parallel or has_history:
        inferred["has_status_or_risk"] = False
    if has_parallel:
        inferred["is_parallel_concepts"] = True
    if has_history:
        inferred["is_chronological_history"] = True
    if isinstance(explicit_features, dict):
        inferred.update(explicit_features)
    return inferred


def evaluate_asset_gates(
    target_id: str,
    features: dict[str, Any] | None = None,
    *,
    policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate all applicable policy rules for a visual target under Kleene 3-valued logic."""
    pol = policy if policy is not None else load_visual_policy()
    feat = features if isinstance(features, dict) else {}
    matched_rules = list((pol.get("by_target") or {}).get(target_id, []))
    blocked: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    reviews: list[dict[str, Any]] = []
    passed: list[str] = []
    not_assessable: list[dict[str, Any]] = []
    missing_fields: list[str] = []

    for rule in matched_rules:
        status = evaluate_rule(rule, feat)
        rid = rule["id"]
        if status == "block":
            blocked.append({"rule_id": rid, "reason": rule["reason"], "alternatives": list(rule.get("alternatives") or [])})
        elif status == "warning":
            warnings.append({"rule_id": rid, "reason": rule["reason"], "alternatives": list(rule.get("alternatives") or [])})
        elif status == "review":
            reviews.append({"rule_id": rid, "reason": rule["reason"], "alternatives": list(rule.get("alternatives") or [])})
        elif status == "pass":
            passed.append(rid)
        elif status == "not_assessable":
            miss = collect_missing_fields(rule["predicate"], feat)
            for mf in miss:
                if mf not in missing_fields:
                    missing_fields.append(mf)
            not_assessable.append({"rule_id": rid, "kind": rule["kind"], "missing_fields": miss})

    if blocked:
        gate_status = "blocked"
    elif any(item["kind"] == "require" for item in not_assessable):
        gate_status = "not_assessable"
    else:
        gate_status = "admissible"

    return {
        "target": target_id,
        "gate_status": gate_status,
        "is_blocked": bool(blocked),
        "blocked_rules": blocked,
        "warning_rules": warnings,
        "review_rules": reviews,
        "passed_rules": passed,
        "not_assessable_rules": not_assessable,
        "missing_evidence_fields": missing_fields,
    }


# ---------------------------------------------------------------------------
# 3. Extensible Audience Profile & BD Context Vectorizers (Hard-Clamped)
# ---------------------------------------------------------------------------

def _clamp(value: float, lo: float = -1.0, hi: float = 1.0) -> float:
    if not _is_finite_number(value):
        return 0.0
    return max(lo, min(hi, float(value)))


def normalize_audience_profile(
    audience_profile: str | dict[str, Any] | None,
    *,
    scoring_model: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize an optional audience profile into a safe [-1, 1]^3 effective context vector.

    Supports:
    - None -> zero vector (neutral deterministic fallback)
    - Preset name string (e.g. 'executive_c_suite', 'it_finance_reviewer')
    - Structured dict: {'preset': ..., 'dimensions': {...}, 'confidence': 0..1}
      Unknown future dimensions are preserved under 'extra_dimensions' for forward headroom.
    """
    model = scoring_model or load_visual_policy().get("scoring_model") or DEFAULT_SCORING_MODEL
    presets = model.get("audience_presets") or DEFAULT_SCORING_MODEL["audience_presets"]
    ext_proj = model.get("extended_dimension_projection") or DEFAULT_SCORING_MODEL["extended_dimension_projection"]

    base = [0.0, 0.0, 0.0]  # [time_pressure, audit_precision, risk_governance]
    preset_used = "neutral"
    confidence = 1.0
    extra_dims: dict[str, float] = {}

    if audience_profile is None:
        return {
            "preset": "neutral",
            "confidence": 1.0,
            "vector": [0.0, 0.0, 0.0],
            "extra_dimensions": {},
            "active": False,
        }

    if isinstance(audience_profile, str):
        key = audience_profile.strip().lower()
        p = presets.get(key)
        if isinstance(p, dict):
            preset_used = key
            base = [
                _clamp(p.get("time_pressure", 0.0)),
                _clamp(p.get("audit_precision", 0.0)),
                _clamp(p.get("risk_governance", 0.0)),
            ]
        return {
            "preset": preset_used,
            "confidence": 1.0,
            "vector": [round(v, 4) for v in base],
            "extra_dimensions": {},
            "active": any(abs(v) > 1e-9 for v in base),
        }

    if not isinstance(audience_profile, dict):
        return {"preset": "neutral", "confidence": 1.0, "vector": [0.0, 0.0, 0.0], "extra_dimensions": {}, "active": False}

    raw_preset = str(audience_profile.get("preset") or "").strip().lower()
    if raw_preset and raw_preset in presets:
        preset_used = raw_preset
        p = presets[raw_preset]
        base = [
            _clamp(p.get("time_pressure", 0.0)),
            _clamp(p.get("audit_precision", 0.0)),
            _clamp(p.get("risk_governance", 0.0)),
        ]

    dims = audience_profile.get("dimensions") if isinstance(audience_profile.get("dimensions"), dict) else audience_profile
    direct_keys = ("time_pressure", "audit_precision", "risk_governance")
    for idx, k in enumerate(direct_keys):
        if k in dims and _is_finite_number(dims[k]):
            base[idx] = _clamp(dims[k])

    # Project extended personality/cognitive dimensions cleanly into the 3D core space
    for k, val in dims.items():
        if k in direct_keys or k in ("preset", "confidence", "schema_version", "dimensions"):
            continue
        if not _is_finite_number(val):
            continue
        cv = _clamp(val)
        if k in ext_proj:
            proj = ext_proj[k]
            for idx in range(3):
                base[idx] += 0.35 * cv * float(proj[idx])
        else:
            extra_dims[k] = round(cv, 4)

    raw_conf = audience_profile.get("confidence", 1.0)
    confidence = _clamp(raw_conf, 0.0, 1.0) if _is_finite_number(raw_conf) else 1.0
    effective = [round(_clamp(v) * confidence, 4) for v in base]
    return {
        "preset": preset_used,
        "confidence": round(confidence, 4),
        "vector": effective,
        "extra_dimensions": extra_dims,
        "active": any(abs(v) > 1e-9 for v in effective),
    }


VALID_OBSERVATION_EPISTEMIC = frozenset({
    "explicit", "confirmed", "observed", "reported", "inferred", "unknown", "stale",
})
HARD_TRUSTED_PROVENANCE = frozenset({"explicit", "confirmed", "observed", "reported"})


def normalize_audience_context(
    audience_context: dict[str, Any] | None,
    *,
    legacy_audience_profile: str | dict[str, Any] | None = None,
    scoring_model: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize Audience Context v1 (natural-language + task-situated, zero personality_score).

    Preserves full natural language, filters observable historical behaviors by current task
    context, formalizes ONLY measurable quantitative constraints (time budget, explicit hard
    obligations), and keeps optional legacy 6D audience_profile strictly as a secondary prior.
    """
    legacy_info = normalize_audience_profile(legacy_audience_profile, scoring_model=scoring_model)
    if audience_context is None:
        return {
            "schema_version": "htr.audience-context.v1",
            "active": False,
            "raw_description": "",
            "reader_profile": {"role": None, "authority": None, "domain_knowledge": {}},
            "current_task": {"objective": "", "time_budget_seconds": None},
            "active_observations": [],
            "inactive_observations_count": 0,
            "unverified_or_stale_observations_count": 0,
            "active_preferences": [],
            "mandatory_obligations": [],
            "topic_knowledge_gaps": [],
            "stakeholders_summary": {
                "count": 0,
                "policy": "pareto_non_averaged_mandatory_union",
                "veto_roles": [],
            },
            "unknowns": [],
            "conflicts": [],
            "formalized_constraints": {},
            "task_context_vector": [0.0, 0.0, 0.0],
            "combined_vector": list(legacy_info["vector"]),
            "legacy_prior": legacy_info,
        }

    if not isinstance(audience_context, dict):
        raise ValueError("audience_context must be a JSON object")
    if "personality_score" in audience_context or "personality_scores" in audience_context:
        raise ValueError(
            "audience_context forbids personality_score; express traits as raw_description, "
            "sourced observations, current_task, active_preferences, and mandatory_obligations"
        )

    raw_desc = str(audience_context.get("raw_description") or "").strip()
    raw_task = audience_context.get("current_task") if isinstance(audience_context.get("current_task"), dict) else {}
    objective = str(raw_task.get("objective") or "").strip()
    domain = str(raw_task.get("domain") or "").strip()
    sensitivity = str(raw_task.get("sensitivity_level") or "").strip().lower()
    raw_tb = raw_task.get("time_budget_seconds")
    time_budget_sec: int | None = None
    if raw_tb is not None:
        if type(raw_tb) is bool or not isinstance(raw_tb, (int, float)) or not math.isfinite(raw_tb) or raw_tb <= 0:
            raise ValueError("current_task.time_budget_seconds must be a positive number")
        time_budget_sec = int(round(raw_tb))

    # Match observations whose applicable_context aligns with current task objective/domain/sensitivity
    task_tokens = {
        tok.casefold()
        for tok in (objective, domain, sensitivity)
        if tok
    }
    raw_obs = audience_context.get("observations") or []
    if not isinstance(raw_obs, list):
        raise ValueError("audience_context.observations must be a list")

    active_obs: list[dict[str, Any]] = []
    inactive_count = 0
    unverified_or_stale_count = 0
    for idx, obs in enumerate(raw_obs):
        if not isinstance(obs, dict):
            raise ValueError(f"audience_context.observations[{idx}] must be an object")
        beh = str(obs.get("behavior") or "").strip()
        if not beh:
            raise ValueError(f"audience_context.observations[{idx}].behavior must be non-empty")
        src_ref = str(obs.get("source_ref") or "").strip()
        raw_ep = obs.get("provenance") or obs.get("epistemic_status")
        if raw_ep is None or not str(raw_ep).strip():
            # Unsourced observation without explicit provenance defaults to 'inferred' (untrusted), NEVER 'observed'
            ep = "observed" if src_ref else "inferred"
        else:
            ep = str(raw_ep).strip().lower()
        if ep not in VALID_OBSERVATION_EPISTEMIC:
            raise ValueError(f"audience_context.observations[{idx}].epistemic_status invalid: {ep!r}")
        # Hard constraints require explicit/confirmed provenance OR an 'observed' entry backed by a non-empty source_ref
        trusted_hard = (ep in {"explicit", "confirmed"}) or (ep == "observed" and bool(src_ref))
        if not trusted_hard:
            unverified_or_stale_count += 1
        app_ctx = obs.get("applicable_context")
        if isinstance(app_ctx, str):
            ctx_list = [c.strip().casefold() for c in app_ctx.split(",") if c.strip()]
        elif isinstance(app_ctx, list):
            ctx_list = [str(c).strip().casefold() for c in app_ctx if str(c).strip()]
        else:
            ctx_list = []
        is_general = not ctx_list or any(c in {"*", "all", "general"} for c in ctx_list)
        matches_task = is_general or any(
            (c in task_tokens) or any(c in t or t in c for t in task_tokens)
            for c in ctx_list
        )
        entry = {
            "behavior": beh,
            "source_ref": src_ref,
            "epistemic_status": ep,
            "provenance": ep,
            "trusted_for_hard_constraints": trusted_hard,
            "applicable_context": ctx_list or ["general"],
        }
        if matches_task and ep != "stale":
            active_obs.append(entry)
        else:
            inactive_count += 1

    # ADUM v2 Reader Layer: topic-scoped domain knowledge K_{r,d} (never global technical_level)
    raw_reader = audience_context.get("reader_profile") if isinstance(audience_context.get("reader_profile"), dict) else {}
    if "personality_score" in raw_reader or "personality_scores" in raw_reader:
        raise ValueError("reader_profile forbids personality_score")
    raw_dk = raw_reader.get("domain_knowledge") if isinstance(raw_reader.get("domain_knowledge"), dict) else {}
    domain_knowledge: dict[str, float] = {}
    for dk_k, dk_v in raw_dk.items():
        if _is_finite_number(dk_v):
            domain_knowledge[str(dk_k).strip().casefold()] = round(_clamp(float(dk_v), 0.0, 1.0), 4)
    reader_profile = {
        "role": str(raw_reader.get("role") or "").strip() or None,
        "authority": str(raw_reader.get("authority") or "").strip() or None,
        "domain_knowledge": domain_knowledge,
    }

    # ADUM v2 Topic-Scoped Knowledge Gap G_j = max(0, E_j - K_{r,d}) (AKR-02 L8148)
    # When reader's knowledge in domain t_dom is UNKNOWN (missing), NEVER fabricate K_{r,d}=0.0!
    raw_reqs = audience_context.get("topic_knowledge_requirements") or []
    if not isinstance(raw_reqs, list):
        raise ValueError("audience_context.topic_knowledge_requirements must be a list")
    topic_knowledge_gaps: list[dict[str, Any]] = []
    for idx, req in enumerate(raw_reqs):
        if not isinstance(req, dict):
            raise ValueError(f"topic_knowledge_requirements[{idx}] must be an object")
        topic = str(req.get("topic") or "").strip()
        t_dom = str(req.get("domain") or topic).strip().casefold()
        e_req = req.get("required_level")
        if not topic or not _is_finite_number(e_req):
            raise ValueError(f"topic_knowledge_requirements[{idx}] requires topic and numeric required_level in [0,1]")
        e_val = _clamp(float(e_req), 0.0, 1.0)
        if t_dom not in domain_knowledge:
            topic_knowledge_gaps.append({
                "topic": topic,
                "domain": t_dom,
                "required_level": round(e_val, 4),
                "reader_level": None,
                "gap": None,
                "gap_status": "unknown_reader_knowledge",
                "needs_background_context": False,
                "needs_knowledge_check": True,
            })
        else:
            k_val = domain_knowledge[t_dom]
            gap = round(max(0.0, e_val - k_val), 4)
            topic_knowledge_gaps.append({
                "topic": topic,
                "domain": t_dom,
                "required_level": round(e_val, 4),
                "reader_level": round(k_val, 4),
                "gap": gap,
                "gap_status": "estimated_gap" if gap > 0.15 else "sufficient_knowledge",
                "needs_background_context": gap > 0.15,
                "needs_knowledge_check": False,
            })

    # ADUM v2 Multi-Stakeholder Non-Averaged Pareto Mandatory Union (AKR-02 L8222-8250)
    active_prefs = [str(x).strip() for x in (audience_context.get("active_preferences") or []) if str(x).strip()]
    obligations = [str(x).strip() for x in (audience_context.get("mandatory_obligations") or []) if str(x).strip()]
    unknowns = [str(x).strip() for x in (audience_context.get("unknowns") or []) if str(x).strip()]
    conflicts = [str(x).strip() for x in (audience_context.get("conflicts") or []) if str(x).strip()]

    raw_stakeholders = audience_context.get("stakeholders") or []
    if not isinstance(raw_stakeholders, list):
        raise ValueError("audience_context.stakeholders must be a list")
    veto_roles: list[str] = []
    for idx, sh in enumerate(raw_stakeholders):
        if not isinstance(sh, dict):
            raise ValueError(f"audience_context.stakeholders[{idx}] must be an object")
        if "personality_score" in sh or "personality_scores" in sh:
            raise ValueError(f"stakeholders[{idx}] forbids personality_score")
        sh_role = str(sh.get("role") or f"stakeholder_{idx}").strip()
        auth = str(sh.get("authority") or "").strip().lower()
        if auth in {"veto", "approver", "decision_maker", "final_approver"}:
            veto_roles.append(sh_role)
        # Mandatory obligations are UNIONED (never averaged!) across all stakeholders
        for ob in (sh.get("mandatory_obligations") or []):
            ob_s = str(ob).strip()
            if ob_s and ob_s not in obligations:
                obligations.append(ob_s)
        for uk in (sh.get("unknowns") or []):
            uk_s = str(uk).strip()
            if uk_s and uk_s not in unknowns:
                unknowns.append(uk_s)
        for cf in (sh.get("conflicts") or []):
            cf_s = str(cf).strip()
            if cf_s and cf_s not in conflicts:
                conflicts.append(cf_s)

    # Formalize ONLY observable, task-relevant measurable constraints (exclude unverified inferred/unknown!)
    formalized: dict[str, Any] = {}
    task_vec = [0.0, 0.0, 0.0]  # [time_pressure, audit_precision, risk_governance]
    if time_budget_sec is not None:
        formalized["time_budget_seconds"] = time_budget_sec
        if time_budget_sec <= 600:
            task_vec[0] += 0.65
        elif time_budget_sec <= 1200:
            task_vec[0] += 0.25
        elif time_budget_sec >= 2400:
            task_vec[0] -= 0.20

    trusted_obs_behaviors = [o["behavior"] for o in active_obs if o["trusted_for_hard_constraints"]]
    signal_clauses = [
        str(x).strip()
        for x in ([objective, domain, sensitivity] + trusted_obs_behaviors + obligations)
        if str(x).strip()
    ]
    _NEG_PAT = re.compile(
        r"(?:\bno\b|\bnot\s+required\b|\bnot\s+needed\b|\bwithout\b|\bexempt\s+from\b|\bskip\b|\bdo\s+not\s+require\b|无需|不需要|不必|免于|豁免|不要求)",
        re.IGNORECASE,
    )

    def _classify_signal(keywords: tuple[str, ...]) -> tuple[bool, bool]:
        pos_hit = False
        neg_hit = False
        for clause in signal_clauses:
            low_c = clause.casefold()
            if any(k in low_c for k in keywords):
                if _NEG_PAT.search(low_c):
                    neg_hit = True
                else:
                    pos_hit = True
        return pos_hit, neg_hit

    explicit_exemptions: list[str] = []
    risk_pos, risk_neg = _classify_signal(("风险", "risk", "安全", "security", "合规", "compliance", "保密", "sensitive"))
    if risk_pos:
        formalized["risk_disclosure_required"] = True
        task_vec[2] += 0.55
    elif risk_neg:
        explicit_exemptions.append("risk_disclosure_exempted")

    ev_pos, ev_neg = _classify_signal(("审计", "audit", "财务", "finance", "投资回报", "roi", "预算", "budget", "口径", "精确", "对账"))
    if ev_pos:
        formalized["evidence_precision_required"] = True
        task_vec[1] += 0.55
    elif ev_neg:
        explicit_exemptions.append("evidence_precision_exempted")

    verb_pos, verb_neg = _classify_signal(("原样", "verbatim", "表单", "form_template", "审批单"))
    if verb_pos:
        formalized["verbatim_carrier_required"] = True
    elif verb_neg:
        explicit_exemptions.append("verbatim_carrier_exempted")

    tech_pos, tech_neg = _classify_signal(("技术细节", "technical_detail", "架构安全", "控制措施"))
    if tech_pos:
        formalized["technical_detail_required"] = True
        task_vec[1] += 0.25
    elif tech_neg:
        explicit_exemptions.append("technical_detail_exempted")

    if explicit_exemptions:
        formalized["explicit_exemptions"] = explicit_exemptions
    if obligations:
        formalized["mandatory_obligation_count"] = len(obligations)
    if any(g["needs_background_context"] for g in topic_knowledge_gaps):
        formalized["background_context_required_topics"] = [
            g["topic"] for g in topic_knowledge_gaps if g["needs_background_context"]
        ]
    if any(g.get("needs_knowledge_check") for g in topic_knowledge_gaps):
        formalized["unknown_reader_knowledge_topics"] = [
            g["topic"] for g in topic_knowledge_gaps if g.get("needs_knowledge_check")
        ]
    if veto_roles:
        formalized["stakeholder_veto_roles"] = veto_roles

    # Combine with optional legacy prior if explicitly passed inside audience_context or parameter
    inner_legacy = audience_context.get("legacy_audience_profile")
    if inner_legacy is not None and legacy_audience_profile is None:
        legacy_info = normalize_audience_profile(inner_legacy, scoring_model=scoring_model)

    task_vec_clamped = [round(_clamp(v), 4) for v in task_vec]
    combined = [
        round(_clamp(task_vec_clamped[i] + 0.5 * float(legacy_info["vector"][i])), 4)
        for i in range(3)
    ]

    return {
        "schema_version": "htr.audience-context.v1",
        "active": True,
        "raw_description": raw_desc,
        "reader_profile": reader_profile,
        "current_task": {
            "objective": objective,
            "domain": domain or None,
            "sensitivity_level": sensitivity or None,
            "time_budget_seconds": time_budget_sec,
        },
        "active_observations": active_obs,
        "inactive_observations_count": inactive_count,
        "unverified_or_stale_observations_count": unverified_or_stale_count,
        "active_preferences": active_prefs,
        "mandatory_obligations": obligations,
        "topic_knowledge_gaps": topic_knowledge_gaps,
        "stakeholders_summary": {
            "count": len(raw_stakeholders),
            "policy": "pareto_non_averaged_mandatory_union",
            "veto_roles": veto_roles,
        },
        "unknowns": unknowns,
        "conflicts": conflicts,
        "formalized_constraints": formalized,
        "task_context_vector": task_vec_clamped,
        "combined_vector": combined,
        "legacy_prior": legacy_info,
    }


def normalize_bd_context(bd_context: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize optional BD upstream context into a safe [-1, 1]^3 additive context vector + metadata."""
    if not isinstance(bd_context, dict) or not bd_context:
        return {
            "vector": [0.0, 0.0, 0.0],
            "comparison_group_id": None,
            "series_consistency": False,
            "extra_fields": [],
            "active": False,
        }
    vec = [0.0, 0.0, 0.0]
    stakes = str(bd_context.get("decision_stakes") or "").strip().lower()
    if stakes in ("high", "critical", "board", "excom"):
        vec[0] += 0.35
        vec[2] += 0.45
    elif stakes in ("low", "exploratory"):
        vec[0] -= 0.20
    controversy = bd_context.get("controversy_level")
    if _is_finite_number(controversy):
        c_val = _clamp(controversy, 0.0, 1.0)
        vec[1] += 0.40 * c_val
        vec[2] += 0.50 * c_val
    maturity = str(bd_context.get("evidence_maturity") or "").strip().lower()
    if maturity in ("audit_ready", "financial", "compliance"):
        vec[1] += 0.45
        vec[2] += 0.35
    elif maturity in ("early_hypothesis", "draft"):
        vec[0] += 0.25
        vec[1] -= 0.20

    known_keys = {
        "decision_stakes", "controversy_level", "evidence_maturity",
        "comparison_group_id", "series_consistency", "report_stage", "alignment_gap",
    }
    extra = sorted(k for k in bd_context if k not in known_keys)
    eff = [round(_clamp(v), 4) for v in vec]
    return {
        "vector": eff,
        "comparison_group_id": str(bd_context["comparison_group_id"]).strip() if bd_context.get("comparison_group_id") else None,
        "series_consistency": bool(bd_context.get("series_consistency", False)),
        "extra_fields": extra,
        "active": any(abs(v) > 1e-9 for v in eff),
    }


# ---------------------------------------------------------------------------
# 4. Contextual Utility, Scale-Invariant Nested Logit (IIA-Proof), M05 Box
# ---------------------------------------------------------------------------

def score_asset_utility(
    capability_phi: list[float],
    context_vec: list[float],
    *,
    warning_count: int = 0,
    scoring_model: dict[str, Any] | None = None,
) -> tuple[float, list[float]]:
    """Compute U(x, b, a, v) = theta0^T phi + c^T W phi - warn_penalty * warnings."""
    model = scoring_model or load_visual_policy().get("scoring_model") or DEFAULT_SCORING_MODEL
    theta0 = model.get("theta0") or DEFAULT_SCORING_MODEL["theta0"]
    W = model.get("W_context") or DEFAULT_SCORING_MODEL["W_context"]
    warn_pen = float(model.get("warn_penalty", 0.45))

    eff_w = [float(theta0[j]) for j in range(5)]
    for k in range(3):
        ck = float(context_vec[k])
        if abs(ck) > 1e-12:
            for j in range(5):
                eff_w[j] += ck * float(W[k][j])
    u = sum(eff_w[j] * float(capability_phi[j]) for j in range(5)) - warn_pen * warning_count
    return u, eff_w


def compute_nested_family_probabilities(
    items: list[dict[str, Any]],
    *,
    tau: float = 0.5,
    temperature: float = 1.0,
) -> dict[str, Any]:
    """Scale-invariant Nested Logit using Log-Mean-Exp family inclusive values (IIA-proof)."""
    by_family: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        by_family.setdefault(str(it["family"]), []).append(it)
    if not by_family:
        return {"family_probabilities": {}, "item_probabilities": {}}

    tau = max(0.05, float(tau))
    temp = max(0.05, float(temperature))

    iv_map: dict[str, float] = {}
    for fam, members in by_family.items():
        us = [float(m["utility"]) / tau for m in members]
        m_max = max(us)
        # Log-Mean-Exp: subtracting log(len(members)) eliminates Red Bus / Blue Bus family inflation!
        lme = m_max + math.log(sum(math.exp(u - m_max) for u in us) / len(us))
        iv_map[fam] = tau * lme

    max_iv = max(iv_map.values())
    fam_exps = {fam: math.exp((iv - max_iv) / temp) for fam, iv in iv_map.items()}
    fam_z = sum(fam_exps.values()) or 1.0
    fam_probs = {fam: round(val / fam_z, 4) for fam, val in fam_exps.items()}

    item_probs: dict[str, float] = {}
    for fam, members in by_family.items():
        pf = fam_exps[fam] / fam_z
        us = [float(m["utility"]) / tau for m in members]
        m_max = max(us)
        exps = [math.exp(u - m_max) for u in us]
        z = sum(exps) or 1.0
        for m, e in zip(members, exps):
            item_probs[str(m["id"])] = round(pf * (e / z), 4)

    return {"family_probabilities": fam_probs, "item_probabilities": item_probs}


def certify_m05_dominance(
    top1_utility: float,
    top2_utility: float | None,
    effective_weights: list[float],
    *,
    feature_error_b: float = 0.04,
) -> dict[str, Any]:
    """Compute worst-case M05 feature-error-box dominance margin between top-1 and top-2."""
    radius = sum(abs(float(w)) for w in effective_weights) * float(feature_error_b)
    if top2_utility is None:
        return {
            "margin_top1_vs_top2": None,
            "error_box_radius": round(radius, 4),
            "certified_strict_dominance": False,
            "dominance_status": "insufficient_candidates",
            "author_discretion_tie": True,
        }
    margin = float(top1_utility) - float(top2_utility)
    strict = margin > radius
    return {
        "margin_top1_vs_top2": round(margin, 4),
        "error_box_radius": round(radius, 4),
        "certified_strict_dominance": strict,
        "dominance_status": "certified_strict_dominance" if strict else "within_error_box_tie",
        "author_discretion_tie": not strict,
    }


# ---------------------------------------------------------------------------
# 5. Live Structural Archetype Inspectors (Swimlane / House Pillars / Charts)
# ---------------------------------------------------------------------------

def inspect_swimlane_block(block: dict[str, Any], page: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Detect sparse diagonal strict-chain swimlanes (FLOW-02 / swimlane_sparse_diagonal)."""
    if not isinstance(block, dict) or block.get("block") != "swimlane_flow":
        return None
    lanes = block.get("lanes") or []
    stages = block.get("stages") or []
    nodes = block.get("nodes") or []
    edges = block.get("edges") or []
    if not isinstance(lanes, list) or not isinstance(stages, list) or not isinstance(nodes, list):
        return None
    lane_count = len(lanes)
    stage_count = len(stages)
    if lane_count < 3 or stage_count < 4 or not nodes:
        return None

    # Allow explicit author declaration when 2D role*stage RACI lookup is truly the audience query
    if block.get("requires_2d_role_lookup") is True or (isinstance(page, dict) and page.get("requires_2d_role_lookup") is True):
        return None

    occ_cells = {
        (n.get("lane"), n.get("stage"))
        for n in nodes
        if isinstance(n, dict) and n.get("lane") is not None and n.get("stage") is not None
    }
    occupancy = len(occ_cells) / max(1, lane_count * stage_count)
    if occupancy >= 0.35:
        return None

    nested_lanes = any(isinstance(ln, dict) and bool(ln.get("group")) for ln in lanes)
    if nested_lanes:
        return None

    by_stage: dict[int, int] = {}
    node_stage: dict[str, int] = {}
    for n in nodes:
        if not isinstance(n, dict):
            continue
        st = int(n.get("stage", 0))
        by_stage[st] = by_stage.get(st, 0) + 1
        if n.get("id") is not None:
            node_stage[str(n["id"])] = st
    concurrent_stages = sum(1 for c in by_stage.values() if c > 1)
    if concurrent_stages > 0:
        return None

    in_deg = {nid: 0 for nid in node_stage}
    out_deg = {nid: 0 for nid in node_stage}
    return_edges = 0
    for e in (edges if isinstance(edges, list) else []):
        if not isinstance(e, dict):
            continue
        u, v = str(e.get("from", "")), str(e.get("to", ""))
        if u in out_deg:
            out_deg[u] += 1
        if v in in_deg:
            in_deg[v] += 1
        if u in node_stage and v in node_stage and node_stage[v] <= node_stage[u]:
            return_edges += 1
    if return_edges > 0:
        return None

    strict_chain = (
        len(nodes) >= 2
        and max(in_deg.values(), default=0) <= 1
        and max(out_deg.values(), default=0) <= 1
        and (not edges or len(edges) == len(nodes) - 1)
    )
    if not strict_chain:
        return None

    return {
        "category": "swimlane_sparse_diagonal",
        "rule_id": "FLOW-02",
        "block_id": block.get("id", "?"),
        "lanes": lane_count,
        "stages": stage_count,
        "occupied_cells": len(occ_cells),
        "occupancy": round(occupancy, 3),
        "summary": (
            f"swimlane_flow({block.get('id', '?')}) 为 {lane_count}×{stage_count} 稀疏对角线单链"
            f"（占用率 {len(occ_cells)}/{lane_count * stage_count} = {occupancy:.0%} < 35%，0 并发、0 返工回边），"
            f"大量画布沦为空白格"
        ),
        "advice": (
            "单主路径多人交接优先改用 ui.step_sequence（以每步底部 owner/SLA 责任条保留全部权责，消除 70%+ 空白格）；"
            "仅当听众确实需要按「角色×阶段」二维反查权责时，保留泳道并显式标注 requires_2d_role_lookup=true"
        ),
    }


def inspect_house_pillars_block(block: dict[str, Any]) -> dict[str, Any] | None:
    """Detect hollow / misapplied house_pillars (ARCH-01/ARCH-02 / house_pillars_generic_shell)."""
    if not isinstance(block, dict) or block.get("block") != "house_pillars":
        return None
    bid = block.get("id", "?")
    roof = block.get("roof")
    foundation = block.get("foundation")
    pillars = block.get("pillars") or []

    def _nonempty_text(obj: Any) -> str:
        if isinstance(obj, str):
            return obj.strip()
        if isinstance(obj, dict):
            parts = [str(obj.get(k) or "").strip() for k in ("title", "label", "subtitle", "text")]
            items = obj.get("items") or []
            if isinstance(items, list):
                parts.extend(str(it).strip() for it in items if isinstance(it, str))
            return " ".join(p for p in parts if p)
        return ""

    roof_txt = _nonempty_text(roof)
    found_txt = _nonempty_text(foundation)
    reasons: list[str] = []
    if not roof_txt:
        reasons.append("缺少真实屋顶目标（roof）")
    if not found_txt:
        reasons.append("缺少真实共享地基（foundation）")
    else:
        # Check if foundation is buzzword-only without concrete sub-items
        found_items = foundation.get("items") if isinstance(foundation, dict) and isinstance(foundation.get("items"), list) else []
        compact = re.sub(r"[\s·•、,/|｜—-]+", "", found_txt).lower()
        if not found_items and any(compact == t.lower() for t in _GENERIC_FOUNDATION_TERMS):
            reasons.append(f"地基仅为空泛口号（{found_txt!r}）而无具体共享机制")

    pillar_titles = [
        str(p.get("title") or p.get("label") or "").strip()
        for p in (pillars if isinstance(pillars, list) else [])
        if isinstance(p, dict)
    ]
    if pillar_titles:
        seq_hits = sum(1 for t in pillar_titles if _SEQUENTIAL_PILLAR_RE.search(t))
        if seq_hits >= 2:
            reasons.append("支柱标题实为先后步骤/阶段序列（非并行支柱）")
        layer_hits = sum(1 for t in pillar_titles if _IT_LAYER_PILLAR_RE.search(t))
        if layer_hits >= 2:
            reasons.append("支柱标题实为技术分层（非战略支柱）")

    if not reasons:
        return None
    return {
        "category": "house_pillars_generic_shell",
        "rule_id": "ARCH-01/02",
        "block_id": bid,
        "reasons": reasons,
        "summary": f"house_pillars({bid}) 疑似假战略屋套壳：{'；'.join(reasons)}",
        "advice": "无真实地基/屋顶的业务能力盘点请改用 ui.business_capability_map；先后阶段改用 ui.chevron_flow/step_sequence；技术分层改用 ui.architecture_frame",
    }


def inspect_chart_misuse_block(block: dict[str, Any]) -> dict[str, Any] | None:
    """Advisory check for non-monotonic funnel values or overcrowded pie/donut charts (>6 slices)."""
    if not isinstance(block, dict):
        return None
    btype = block.get("block")
    bid = block.get("id", "?")
    if btype == "funnel_flow":
        stages = block.get("stages") or []
        vals: list[float] = []
        for st in (stages if isinstance(stages, list) else []):
            if not isinstance(st, dict):
                continue
            raw = st.get("value")
            if _is_finite_number(raw):
                vals.append(float(raw))
        if len(vals) >= 2 and any(vals[i + 1] > vals[i] + 1e-9 for i in range(len(vals) - 1)):
            return {
                "category": "chart_misuse_advisory",
                "rule_id": "DATA-FUNNEL",
                "block_id": bid,
                "summary": f"funnel_flow({bid}) 阶段数值非单调递减 ({vals})，违背漏斗逐层收敛前提",
                "advice": "非单调增减请改用 ui.budget_bridge（瀑布桥）或 chart.bar_horizontal",
            }
    if btype == "ft_chart":
        asset = str(block.get("asset") or "").lower()
        if any(k in asset for k in ("pie", "donut")):
            data = block.get("data") if isinstance(block.get("data"), dict) else {}
            cats = data.get("categories") or data.get("labels") or data.get("items") or []
            if isinstance(cats, list) and len(cats) > 6:
                return {
                    "category": "chart_misuse_advisory",
                    "rule_id": "DATA-PIE",
                    "block_id": bid,
                    "summary": f"ft_chart({bid}, {asset}) 含 {len(cats)} 个切片（>6），扇区辨识度严重下降",
                    "advice": "超过 6 项构成对比请合并尾部为「其他」或改用 chart.bar_horizontal / ui.composition_bar",
                }
    return None


def audit_page_topology_fit(page: dict[str, Any]) -> list[dict[str, Any]]:
    """Walk a page's blocks and return all topology archetype fit flags."""
    flags: list[dict[str, Any]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            for fn in (inspect_swimlane_block, inspect_house_pillars_block, inspect_chart_misuse_block):
                res = fn(node, page) if fn is inspect_swimlane_block else fn(node)
                if res:
                    flags.append(res)
            for key in ("blocks", "items", "children"):
                child = node.get(key)
                if isinstance(child, list):
                    for item in child:
                        _walk(item)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(page)
    return flags
