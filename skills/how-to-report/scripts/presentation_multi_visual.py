"""Relation-driven 2-3 visual layout topologies, hard quality gates, and recovery plans.

Extends declarative auto_layout beyond rigid 2-item focal/context pairs so
reporting slides whose content genuinely requires 2 or 3 visuals can declare
their discourse relation, enforce hard intra-card whitespace & visual hierarchy
gates, and receive actionable recovery / two-slide split plans when co-layout
is physically infeasible.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from fractions import Fraction
import math

from presentation_capacity import block_capacity
from presentation_copy_budget import RECOMMENDED_MAX

DEFAULT_MAX_UNUSED_INNER = 0.45
DEFAULT_MIN_FOCAL_SHARE_2 = 0.48
DEFAULT_MIN_FOCAL_SHARE_3 = 0.38
DEFAULT_MAX_PEER_SHARE_RATIO = 1.65
DEFAULT_MIN_PEER_SHARE_2 = 0.38
DEFAULT_MIN_PEER_SHARE_3 = 0.24
_GATE_TOLERANCE = 1e-6
_GATE_MARGIN = Fraction(str(_GATE_TOLERANCE))

# Explicit discourse relations for content-driven 2-3 visual slides.
RELATIONS: dict[str, dict] = {
    "overview_detail": {
        "label": "总览 + 细节展开",
        "min_items": 2,
        "max_items": 3,
        "require_equal_balance": False,
        "min_focal_share_2": 0.48,
        "min_focal_share_3": 0.38,
        "description": "一块展示全局框架/总盘定位，另一至两块展开核心机制或明细证据。",
    },
    "parallel_compare": {
        "label": "平权并行对比",
        "min_items": 2,
        "max_items": 3,
        "require_equal_balance": True,
        "min_focal_share_2": None,
        "min_focal_share_3": None,
        "description": "两个或三个同级方案/区域/阶段等权并排或等高堆叠对照，禁止强行压成主辅不对称。",
    },
    "mechanism_rules": {
        "label": "机制流程 + 配套规则",
        "min_items": 2,
        "max_items": 3,
        "require_equal_balance": False,
        "min_focal_share_2": 0.50,
        "min_focal_share_3": 0.40,
        "description": "主视觉展示流程/架构/泳道机制，辅区承接红线规则、权责边界或关键约束。",
    },
    "claim_evidence": {
        "label": "核心主张 + 数据/案例证据",
        "min_items": 2,
        "max_items": 3,
        "require_equal_balance": False,
        "min_focal_share_2": 0.48,
        "min_focal_share_3": 0.38,
        "description": "核心判断/决策主张配 1-2 块定量图表或证据表，保持主视觉足够权重。",
    },
    "cause_effect": {
        "label": "原因/现状 -> 结果/举措",
        "min_items": 2,
        "max_items": 3,
        "require_equal_balance": False,
        "min_focal_share_2": 0.45,
        "min_focal_share_3": 0.36,
        "description": "严格保持从左到右或从上到下的因果阅读顺序，支持 1->1、2->1、1->2 与 3 阶链路。",
    },
    "summary_breakdown": {
        "label": "顶部总括 + 下方多维拆解",
        "min_items": 2,
        "max_items": 3,
        "require_equal_balance": False,
        "min_focal_share_2": 0.45,
        "min_focal_share_3": 0.35,
        "description": "优先 T 型布局（顶部总盘指标/结论，下方 2 栏拆解）或上下分层展开。",
    },
}

_ALLOWED_ROLES = {None, "equal", "focal", "context"}
_ALLOWED_GATE_KEYS = {"max_unused_inner", "min_focal_share", "max_peer_share_ratio", "min_item_share", "max_tail"}
_WIDE_BAND_BLOCKS = frozenset({
    "interval_timeline", "status_track", "chevron_flow", "step_sequence",
    "gantt_roadmap", "kpi_strip", "composition_bar", "process_flow",
})
_SHALLOW_BAND_BLOCKS = frozenset({
    "interval_timeline", "status_track", "chevron_flow", "step_sequence",
    "kpi_strip", "composition_bar",
})


def _block_kind(item: dict) -> str:
    return str(item.get("block", "")).removeprefix("ui.")


def _chart_record_count(item: dict) -> int | None:
    if _block_kind(item) != "ft_chart":
        return None
    data = item.get("data")
    if not isinstance(data, dict):
        return None
    for key in ("categories", "items", "points", "rows", "steps", "nodes"):
        val = data.get(key)
        if isinstance(val, list) and val:
            return len(val)
    series = data.get("series")
    if isinstance(series, list) and series and isinstance(series[0], dict):
        vals = series[0].get("values") or series[0].get("points")
        if isinstance(vals, list) and vals:
            return len(vals)
    return None


def validate_relation_group(group: dict, where: str) -> tuple[str | None, dict]:
    """Validate optional relation & quality_gates on an auto_layout group."""
    relation = group.get("relation")
    gates = group.get("quality_gates")
    if relation is not None:
        if not isinstance(relation, str) or relation not in RELATIONS:
            raise ValueError(
                f"{where}: unsupported auto_layout relation {relation!r}; "
                f"choose from {sorted(RELATIONS)}"
            )
    if gates is not None:
        if not isinstance(gates, dict):
            raise ValueError(f"{where}.quality_gates: expected an object")
        unknown = set(gates) - _ALLOWED_GATE_KEYS
        if unknown:
            raise ValueError(f"{where}.quality_gates: unsupported fields {sorted(unknown)}")
        for k, v in gates.items():
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))
                                  or v <= 0 or not math.isfinite(v)):
                raise ValueError(f"{where}.quality_gates.{k}: expected a positive number or null")
            if k in {"max_unused_inner", "min_focal_share", "min_item_share", "max_tail"} and v is not None and v >= 1.0:
                raise ValueError(f"{where}.quality_gates.{k}: expected a fraction in (0, 1)")
    items = group.get("items")
    if relation is not None:
        spec = RELATIONS[relation]
        if not isinstance(items, list) or not spec["min_items"] <= len(items) <= spec["max_items"]:
            raise ValueError(
                f"{where}: relation {relation!r} expects {spec['min_items']}..{spec['max_items']} items"
            )
        roles = [c.get("focus_role") for c in items]
        bad_roles = [r for r in roles if r not in _ALLOWED_ROLES]
        if bad_roles:
            raise ValueError(f"{where}: unsupported focus_role {bad_roles!r}")
        if roles.count("focal") > 1:
            raise ValueError(f"{where}: at most one item may declare focus_role='focal'")
        if "context" in roles and "focal" not in roles:
            raise ValueError(f"{where}: focus_role='context' requires one sibling with focus_role='focal'")
    else:
        if not isinstance(items, list) or len(items) != 2:
            raise ValueError(f"{where}: without relation, auto_layout expects two semantic items")
        if sorted(str(c.get("focus_role")) for c in items) != ["context", "focal"]:
            raise ValueError(f"{where}: without relation, require one context and one focal")
    return relation, dict(gates or {})


def _clean_item(item: dict) -> dict:
    """Drop 'equal' sentinel focus_role before lowering into standard UI blocks."""
    out = deepcopy(item)
    if out.get("focus_role") == "equal":
        out.pop("focus_role", None)
    return out


def _build_nested(gid: str, topology: dict, items: list[dict]) -> dict:
    """Materialize a declarative topology descriptor into ordinary split/stack blocks."""
    cleaned = [_clean_item(it) for it in items]
    kind = topology["topology"]
    sub_id = f"{gid}--sub"
    if kind == "stack":
        return {"id": gid, "block": "stack", "items": cleaned}
    if kind == "split":
        return {"id": gid, "block": "split", "ratios": list(topology["ratios"]), "items": cleaned}
    if kind == "t_layout":
        # Top item[0] full width; bottom split of item[1], item[2]
        bottom = {"id": sub_id, "block": "split", "ratios": list(topology["sub_ratios"]), "items": [cleaned[1], cleaned[2]]}
        return {"id": gid, "block": "stack", "items": [cleaned[0], bottom]}
    if kind == "inverted_t":
        # Top split of item[0], item[1]; bottom item[2] full width
        top = {"id": sub_id, "block": "split", "ratios": list(topology["sub_ratios"]), "items": [cleaned[0], cleaned[1]]}
        return {"id": gid, "block": "stack", "items": [top, cleaned[2]]}
    if kind == "l_right":
        # Left item[0]; right stack of item[1], item[2]
        right = {"id": sub_id, "block": "stack", "items": [cleaned[1], cleaned[2]]}
        return {"id": gid, "block": "split", "ratios": list(topology["ratios"]), "items": [cleaned[0], right]}
    if kind == "l_left":
        # Left stack of item[0], item[1]; right item[2]
        left = {"id": sub_id, "block": "stack", "items": [cleaned[0], cleaned[1]]}
        return {"id": gid, "block": "split", "ratios": list(topology["ratios"]), "items": [left, cleaned[2]]}
    raise ValueError(f"unsupported topology kind {kind!r}")


def _two_item_topologies(relation: str, items: list[dict]) -> list[dict]:
    focal_idx = next((i for i, c in enumerate(items) if c.get("focus_role") == "focal"), None)

    def _split(r0: int, r1: int) -> dict:
        return {"block": "split", "topology": "split", "ratios": [r0, r1], "relation": relation}

    stack = {"block": "stack", "topology": "stack", "relation": relation}
    if relation == "parallel_compare":
        # Peer comparison: equal split and stack first, narrow ±15% tilt only as gentle fallback.
        return [_split(1, 1), stack, _split(4, 3), _split(3, 4)]
    if relation == "summary_breakdown":
        # Summary on top, breakdown below is the canonical reading flow.
        cands = [stack, _split(1, 1), _split(2, 3), _split(3, 4), _split(1, 2)]
        if focal_idx == 0:
            cands = [stack, _split(1, 1), _split(3, 2), _split(4, 3), _split(2, 1)]
        return cands
    if relation == "mechanism_rules":
        if focal_idx == 0:
            return [_split(3, 2), _split(2, 1), _split(4, 3), _split(1, 1), stack]
        if focal_idx == 1:
            return [_split(2, 3), _split(1, 2), _split(3, 4), _split(1, 1), stack]
        return [_split(3, 2), _split(4, 3), _split(1, 1), _split(2, 3), stack]
    if relation == "cause_effect":
        return [_split(1, 1), _split(4, 3), _split(3, 4), _split(3, 2), _split(2, 3), stack]
    # overview_detail / claim_evidence
    if focal_idx == 0:
        return [_split(3, 2), _split(4, 3), _split(1, 1), _split(2, 1), stack]
    if focal_idx == 1:
        return [_split(2, 3), _split(3, 4), _split(1, 1), _split(1, 2), stack]
    return [_split(1, 1), _split(3, 2), _split(2, 3), _split(4, 3), _split(3, 4), _split(2, 1), _split(1, 2), stack]


def _three_item_topologies(relation: str, items: list[dict]) -> list[dict]:
    focal_idx = next((i for i, c in enumerate(items) if c.get("focus_role") == "focal"), None)
    t_eq = {"block": "stack", "topology": "t_layout", "sub_ratios": [1, 1], "relation": relation}
    t_32 = {"block": "stack", "topology": "t_layout", "sub_ratios": [3, 2], "relation": relation}
    t_23 = {"block": "stack", "topology": "t_layout", "sub_ratios": [2, 3], "relation": relation}
    inv_t = {"block": "stack", "topology": "inverted_t", "sub_ratios": [1, 1], "relation": relation}
    inv_t_32 = {"block": "stack", "topology": "inverted_t", "sub_ratios": [3, 2], "relation": relation}
    inv_t_23 = {"block": "stack", "topology": "inverted_t", "sub_ratios": [2, 3], "relation": relation}
    l_r32 = {"block": "split", "topology": "l_right", "ratios": [3, 2], "relation": relation}
    l_r21 = {"block": "split", "topology": "l_right", "ratios": [2, 1], "relation": relation}
    l_r11 = {"block": "split", "topology": "l_right", "ratios": [1, 1], "relation": relation}
    l_l23 = {"block": "split", "topology": "l_left", "ratios": [2, 3], "relation": relation}
    l_l12 = {"block": "split", "topology": "l_left", "ratios": [1, 2], "relation": relation}
    l_l11 = {"block": "split", "topology": "l_left", "ratios": [1, 1], "relation": relation}
    cols3 = {"block": "split", "topology": "split", "ratios": [1, 1, 1], "relation": relation}
    stack3 = {"block": "stack", "topology": "stack", "relation": relation}

    def _dedup(seq: list[dict]) -> list[dict]:
        seen = set()
        out = []
        for item in seq:
            key = (item["block"], item["topology"], tuple(item.get("ratios") or ()), tuple(item.get("sub_ratios") or ()))
            if key not in seen:
                seen.add(key)
                out.append(item)
        return out

    if relation == "parallel_compare":
        base = [cols3, stack3, t_eq, inv_t]
    elif relation == "summary_breakdown":
        base = [t_eq, t_32, t_23, l_r32, cols3, stack3]
    elif relation == "mechanism_rules":
        if focal_idx == 2:
            base = [l_l23, l_l12, inv_t, inv_t_32, inv_t_23, l_l11, stack3]
        else:
            base = [l_r32, l_r21, t_eq, l_r11, stack3]
    elif relation == "cause_effect":
        if focal_idx == 2:
            base = [l_l23, l_l11, inv_t, inv_t_32, inv_t_23, cols3, stack3]
        elif focal_idx == 0:
            base = [l_r32, l_r11, t_eq, cols3, stack3]
        else:
            base = [cols3, l_l23, l_r32, t_eq, inv_t, stack3]
    else:
        # overview_detail / claim_evidence
        if focal_idx == 0:
            base = [l_r32, t_eq, l_r21, l_r11, t_32, stack3]
        elif focal_idx == 2:
            base = [l_l23, inv_t, inv_t_32, inv_t_23, l_l12, l_l11, stack3]
        else:
            base = [t_eq, t_32, t_23, l_r32, l_l23, cols3, inv_t, stack3]

    # When an intrinsically wide horizontal visual (timeline/track/chevron/kpi_strip/gantt) sits at
    # the start or end of reading order, ensure full-width T / inverted-T bands are explored so it
    # does not get trapped in a cramped 1/3 column with 40%+ empty space underneath.
    extra: list[dict] = []
    if len(items) == 3:
        if _block_kind(items[2]) in _WIDE_BAND_BLOCKS:
            extra.extend([inv_t, inv_t_32, inv_t_23])
        if _block_kind(items[0]) in _WIDE_BAND_BLOCKS:
            extra.extend([t_eq, t_32, t_23])
    return _dedup(base + extra)


_SHAREABLE_SCALE_CHARTS = frozenset({
    "bar", "column", "line", "paired-bar", "paired-column",
    "grouped-bar", "grouped-column", "lollipop", "dot-plot",
})


def _sync_parallel_chart_scales(draft_items: list[dict], resolved_items: list[dict]) -> tuple[list[dict], list[dict]]:
    """Align numeric axis_max/axis_min across same-asset, same-unit peer ft_charts."""
    draft_out = [deepcopy(it) for it in draft_items]
    res_out = [deepcopy(it) for it in resolved_items]
    chart_indices = [
        idx for idx, it in enumerate(res_out)
        if str(it.get("block", "")).removeprefix("ui.") == "ft_chart"
        and str(it.get("asset", "")).removeprefix("chart.") in _SHAREABLE_SCALE_CHARTS
    ]
    if len(chart_indices) < 2:
        return draft_out, res_out
    assets = {str(res_out[i].get("asset", "")).removeprefix("chart.") for i in chart_indices}
    units = {(res_out[i].get("data") or {}).get("unit") for i in chart_indices}
    if len(assets) != 1 or len(units) != 1:
        return draft_out, res_out
    # Respect explicit author axis locks if any chart already declared them
    if any(
        isinstance(res_out[i].get("options"), dict)
        and ("axis_max" in res_out[i]["options"] or "axis_min" in res_out[i]["options"])
        for i in chart_indices
    ):
        return draft_out, res_out
    vals = []
    for i in chart_indices:
        for row in (res_out[i].get("data") or {}).get("series") or ():
            for v in row.get("values") or ():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    vals.append(float(v))
    if not vals:
        return draft_out, res_out
    shared_max = max(vals)
    shared_min = min(vals)
    for i in chart_indices:
        for target in (draft_out[i], res_out[i]):
            opts = dict(target.get("options") or {})
            if shared_max > 0:
                opts["axis_max"] = shared_max
            if shared_min < 0:
                opts["axis_min"] = shared_min
            target["options"] = opts
    return draft_out, res_out


def generate_relation_candidates(original: dict, resolved: dict):
    """Yield (choice_meta, candidate_draft, candidate_resolved) for a relation-declared auto_layout."""
    relation = original["relation"]
    draft_items = original["items"]
    res_items = resolved["items"]
    if relation == "parallel_compare":
        draft_items, res_items = _sync_parallel_chart_scales(draft_items, res_items)
    if len(draft_items) == 2:
        topos = _two_item_topologies(relation, res_items)
    else:
        topos = _three_item_topologies(relation, res_items)
    gid = original["id"]
    for topo in topos:
        draft_node = _build_nested(gid, topo, draft_items)
        resolved_node = _build_nested(gid, topo, res_items)
        choice = {k: v for k, v in topo.items()}
        yield choice, draft_node, resolved_node


def effective_quality_gates(group: dict) -> dict | None:
    """Return active hard quality gate thresholds, or None for legacy opt-out pairs."""
    relation = group.get("relation")
    custom = group.get("quality_gates")
    if relation is None and not custom:
        return None
    n = len(group.get("items") or ())
    spec = RELATIONS.get(relation, {}) if relation else {}
    has_focal = any(c.get("focus_role") == "focal" for c in (group.get("items") or ()))

    gates = {
        "max_unused_inner": DEFAULT_MAX_UNUSED_INNER,
        "min_focal_share": None,
        "max_peer_share_ratio": None,
        "min_item_share": None,
        "max_tail": None,
    }
    if relation:
        # Emphasis within a peer comparison cannot cancel the peer gates.
        # Preserve explicit per-gate overrides (including null) below.
        if spec.get("require_equal_balance"):
            gates["max_peer_share_ratio"] = DEFAULT_MAX_PEER_SHARE_RATIO
            gates["min_item_share"] = DEFAULT_MIN_PEER_SHARE_2 if n == 2 else DEFAULT_MIN_PEER_SHARE_3
        elif has_focal:
            gates["min_focal_share"] = spec.get("min_focal_share_2" if n == 2 else "min_focal_share_3")
    if isinstance(custom, dict):
        for k, v in custom.items():
            gates[k] = v
    return gates


def _precision(value):
    """Rendered fractions have six decimals. Preserve finer custom thresholds."""
    return f"{value:.6f}" if round(value, 6) == value else str(value)


def evaluate_quality_gates(group: dict, metrics: dict, *, checks=None) -> list[tuple[str, str, str]]:
    """Keep the violation protocol and optionally record every active comparison."""
    gates = effective_quality_gates(group)
    if not gates:
        return []
    violations: list[tuple[str, str, str]] = []

    def compare(key, value, ids, code, label, unknown=(), *, threshold_override=None, extra_meta=None):
        threshold = gates.get(key) if threshold_override is None else threshold_override
        if threshold is None:
            return
        floor = key.startswith("min_")
        status = "not_assessable"
        if isinstance(value, (int, float)) and math.isfinite(value):
            # Compare the decimal values in the report. Binary addition can
            # otherwise reject the exact tolerance boundary in either direction.
            delta = Fraction(str(value)) - Fraction(str(threshold))
            failed = (-delta if floor else delta) > _GATE_MARGIN
            status = "rejected" if failed else "partial" if unknown else "passed"
            if failed:
                owner = f" ({', '.join(ids)})" if ids else ""
                op = "below floor" if floor else "exceeds hard gate"
                reason = (f"{label}{owner} {_precision(value)} {op} {_precision(threshold)} "
                          f"(tolerance {_precision(_GATE_TOLERANCE)})")
                violations.append((code, "capacity", reason))
        if checks is not None:
            rec = dict(gate=key, value=value, threshold=threshold, tolerance=_GATE_TOLERANCE,
                       status=status, item_ids=ids, unmeasured_item_ids=list(unknown))
            if extra_meta:
                rec.update(extra_meta)
            checks.append(rec)

    items = group.get("items") or []
    inner = metrics.get("inner_space") or {}
    # Legacy callers supply only the numeric array. In measured layouts a
    # leaf with no child or same-row reference must not count as observed zero.
    unused = ([row["unused_fraction"] for row in inner.values()] if inner
              else metrics.get("unused_inner") or [])
    worst = max((v for v in unused if v is not None), default=None)
    keys = list(inner) if inner else [c.get("id") for c in items]
    compare("max_unused_inner", worst,
            [k for k, v in zip(keys, unused) if k and v is not None and v == worst],
            "inner_void_excess", "intra-card unused space",
            [k for k, v in zip(keys, unused) if k and v is None])
    # Full-width horizontal band recognition: a shallow wide-ribbon focal item (timeline/track/
    # chevron/kpi_strip spanning >=95% of group width over two narrower context columns in T /
    # inverted-T layouts) holds visual primacy via full-span dominance even if its shallow
    # intrinsic aspect ratio yields raw w*h area share slightly below 0.38. Respect explicit locks.
    focal_threshold_override = None
    focal_extra_meta = None
    custom_gates = group.get("quality_gates") if isinstance(group.get("quality_gates"), dict) else {}
    raw_focal_floor = gates.get("min_focal_share")
    slots = metrics.get("slots") or {}
    if (raw_focal_floor is not None and "min_focal_share" not in custom_gates
            and len(items) == 3 and group.get("relation") != "parallel_compare" and slots):
        focal_items = [c for c in items if c.get("focus_role") == "focal" and c.get("id") in slots]
        ctx_items = [c for c in items if c.get("focus_role") == "context" and c.get("id") in slots]
        if len(focal_items) == 1 and len(ctx_items) == 2 and _block_kind(focal_items[0]) in _SHALLOW_BAND_BLOCKS:
            _, _, fw, fh = slots[focal_items[0]["id"]]
            group_left = min(s[0] for s in slots.values())
            group_right = max(s[0] + s[2] for s in slots.values())
            group_w = max(1.0, group_right - group_left)
            ctx_ws = [slots[c["id"]][2] for c in ctx_items]
            if fw >= 0.95 * group_w and fh > 0 and (fw / fh) >= 4.0 and all(cw <= 0.68 * fw for cw in ctx_ws):
                focal_threshold_override = min(raw_focal_floor, 0.28)
                focal_extra_meta = {"band_focal_adjusted": True, "unadjusted_threshold": raw_focal_floor}
    compare("min_focal_share", metrics.get("focal_share"),
            [c["id"] for c in items if c.get("focus_role") == "focal" and c.get("id")],
            "focal_hierarchy_breach", "focal area share",
            threshold_override=focal_threshold_override, extra_meta=focal_extra_meta)
    shares = metrics.get("item_shares") or {}
    low, high = min(shares.values(), default=None), max(shares.values(), default=None)
    compare("min_item_share", low, [k for k, v in shares.items() if v == low],
            "parallel_balance_breach", "minimum peer share")
    compare("max_peer_share_ratio", high / low if low and low > 0 else None,
            [k for k, v in shares.items() if v in (low, high)], "parallel_balance_breach", "peer area ratio")
    compare("max_tail", metrics.get("tail"),
            [c["id"] for c in items if c.get("id")],
            "bottom_void_excess", "bottom empty void")
    return violations


def proportional_columns(group: dict, draft: dict, resolved: dict, parts: list[Fraction]):
    """Materialize ordered widths using the original relation and its effective gates."""
    if len(parts) != len(group["items"]) or sum(parts) != 1:
        return None
    # Prune conflicting custom area requirements with the same gate arithmetic
    # as the observer. Inner space is unknown until the row has been rendered.
    predicted = {item["id"]: round(float(part), 6) for item, part in zip(group["items"], parts)}
    focal = next((predicted[item["id"]] for item in group["items"] if item.get("focus_role") == "focal"), None)
    if min(predicted.values()) <= 0 or evaluate_quality_gates(
            group, dict(item_shares=predicted, focal_share=focal)):
        return None
    scale = math.lcm(*(part.denominator for part in parts))
    ratios = [int(part * scale) for part in parts]
    choice = dict(block="split", topology="split", relation=group["relation"], ratios=ratios)
    return (choice, _build_nested(draft["id"], choice, draft["items"]),
            _build_nested(draft["id"], choice, resolved["items"]))


def focused_columns(draft: dict, resolved: dict, share: Fraction):
    """Equal support widths maximize the narrower column given the focal share.

    Intrinsic minimum dimensions can change actual shares, so every row needs
    a real preflight even when the proposed proportions meet all area gates.
    """
    if not Fraction(1, 3) < share < 1:
        return None
    parts = [share if item.get("focus_role") == "focal" else (1 - share) / 2 for item in draft["items"]]
    return proportional_columns(draft, draft, resolved, parts)


def build_recovery_plan(group: dict, trials: list[dict], copy_floor: dict, resolved_items: list[dict]) -> dict:
    """Produce actionable compact-trim and semantic 2-slide split recovery guidance on exhaustion."""
    relation = group.get("relation")
    codes = [t.get("code") for t in sorted(trials, key=lambda t: t.get("index", 0)) if not t.get("valid")]
    extra_codes = [b.get("code") for t in trials for b in t.get("additional_blockers", ())]
    all_codes = codes + extra_codes
    reflow_only = any(t.get("code") == "inner_void_excess" and not t.get("additional_blockers") for t in trials)

    # 1. Per-item capacity advice at typical split vs full width
    n = len(resolved_items)
    split_w = 576.0 if n == 2 else 374.0
    compact_adjustments: list[dict] = []
    full_verdicts = {}
    downgrade_candidates: list[str] = []
    for item in resolved_items:
        bid = str(item.get("block", "")).removeprefix("ui.")
        chart_asset = item.get("asset") if bid == "ft_chart" else None
        cap_split = block_capacity(bid, slot_width=split_w, slot_height=496.0, chart_asset=chart_asset)
        cap_full = block_capacity(bid, slot_width=1180.0, slot_height=496.0, chart_asset=chart_asset)
        full_verdicts[item["id"]] = cap_full["fit_verdict"]
        rec_count = _chart_record_count(item)
        should_downgrade = (
            bid == "ft_chart"
            and item.get("focus_role") == "context"
            and rec_count is not None and rec_count <= 5
        )
        if should_downgrade:
            downgrade_candidates.append(item["id"])
        compact_adjustments.append({
            "item_id": item["id"],
            "block": f"ui.{bid}",
            "split_slot_verdict": cap_split["fit_verdict"],
            "full_width_verdict": cap_full["fit_verdict"],
            "split_item_label_zh_budget": cap_split["field_char_budgets"]["item_label_single_line"]["zh_chars"],
            "split_max_items": cap_split["item_bounds"]["max_items_at_slot"],
            "downgrade_to_table": should_downgrade,
            "tip": (
                "该辅区图表数据量较少（≤5项），建议降级为紧凑型 ui.evidence_table 保留原数与单位，把画布空间让给主视觉。"
                if should_downgrade else
                ("按实测子框调整栏宽，保留原有文字、顺序和主次关系。" if reflow_only else cap_split["authoring_tip"])
            ),
            "advisory_only": True,
        })

    # 2. Semantic 2-slide split boundary preserving argument order
    if n == 3:
        if relation in {"summary_breakdown", "overview_detail", "claim_evidence"}:
            slide_a = [resolved_items[0]["id"]]
            slide_b = [resolved_items[1]["id"], resolved_items[2]["id"]]
            rationale = "Keep overview/summary full-width on Slide A; pair the two detail/breakdown visuals on Slide B."
        elif relation == "cause_effect":
            slide_a = [resolved_items[0]["id"], resolved_items[1]["id"]]
            slide_b = [resolved_items[2]["id"]]
            rationale = "Present root causes/baseline on Slide A; dedicate Slide B full-width to the solution/impact."
        else:
            slide_a = [resolved_items[0]["id"], resolved_items[1]["id"]]
            slide_b = [resolved_items[2]["id"]]
            rationale = "Split 3-visual slide into a balanced 2-visual slide plus a dedicated full-width focus slide."
    else:
        slide_a = [resolved_items[0]["id"]]
        slide_b = [resolved_items[1]["id"]]
        rationale = "Give each visual full 1180px content width across two consecutive slides while preserving reading order."

    # 3. Root-cause summary and degradation options
    degrade_options = []
    if "text_frame_occluded" in all_codes:
        degrade_options.append(
            "Inspect the reported label and covering objects. Restore layer order and check the exported slide."
        )
    if copy_floor.get("minimum_excess", 0) > 0 or "copy_budget" in all_codes:
        degrade_options.append(
            f"Trim repeated prose across items to fit within {RECOMMENDED_MAX} chars (preserving numbers, units, and qualifiers), or split into 2 slides."
        )
    if "inner_void_excess" in all_codes:
        limit = (effective_quality_gates(group) or {}).get("max_unused_inner")
        gate = f" above {_precision(limit)}" if limit is not None else ""
        degrade_options.append(
            f"Rebalance slots with unused inner space{gate}. Preserve the text, reading order and declared hierarchy. "
            "Review the measured child frames before considering a separate slide."
        )
    if "focal_hierarchy_breach" in all_codes or "parallel_balance_breach" in all_codes:
        degrade_options.append(
            "Rebalance the measured item shares while retaining the declared relation and reading order."
        )
    if "bottom_void_excess" in all_codes:
        degrade_options.append(
            "Move intrinsically wide horizontal visuals (timeline/track/chevron/kpi_strip) into a full-width top/bottom band (T or inverted-T) or stack to eliminate excess bottom empty void."
        )
    if downgrade_candidates:
        degrade_options.append(
            f"Downgrade small-data secondary chart(s) ({', '.join(downgrade_candidates)}) to compact ui.evidence_table preserving exact numbers and units so the primary visual keeps dominance."
        )
    if not reflow_only and any(c["split_slot_verdict"] == "avoid" for c in compact_adjustments):
        wide_ids = [c["item_id"] for c in compact_adjustments if c["split_slot_verdict"] == "avoid"]
        degrade_options.append(
            f"Wide-canvas blocks ({', '.join(wide_ids)}) avoid narrow split columns; place full-width via stack or dedicate a separate slide."
        )
    if not degrade_options:
        degrade_options.append("Use the recommended two-slide split or shorten per-item labels to match compact_adjustments.")

    dominant = Counter(codes).most_common(1)[0][0] if codes else "unmeasured"
    return {
        "relation": relation,
        "dominant_failure_code": dominant,
        "compact_adjustments": compact_adjustments,
        "recommended_two_slide_split": {
            "slide_a_items": slide_a,
            "slide_b_items": slide_b,
            "rationale": rationale,
            "full_width_verdicts": full_verdicts,
        },
        "degrade_options": degrade_options,
    }
