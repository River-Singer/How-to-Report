"""Cognitive-Gaze IR (Reading-Path Gravity, Deductive Hops & Controlled Visual Intervention).

Defines the North-Star intermediate representation for HTR v2:
  1. `gaze_pattern`: explicit reading-path mode, entry anchor, visual information flow
     backbone (Lu et al. CHI 2020), intervention strength, and bilingual layout strategy
     (zh_holistic_multinuclear vs en_focal_open_rail).
  2. `deductive_hops`: intra-slide sequential reasoning DAG (`Hop 1 -> Hop 2 -> ... -> Hop N`)
     mapping each visual/prose block to the executive question it raises or proves.

Pure Python 3.10+ stdlib. Zero ML/probabilistic overhead; deterministic structural validation.
"""
from __future__ import annotations

from typing import Any

GAZE_IR_VERSION = "1.0"

VALID_GAZE_MODES = frozenset({
    "natural_gravity",
    "kappa_flow",
    "radial_focus",
    "convergent_arc",
    "spatial_metaphor",
})

VALID_ENTRY_ANCHORS = frozenset({
    "top_left",
    "center",
    "left_edge",
    "top_band",
})

VALID_FLOW_BACKBONES = frozenset({
    "z_scan",
    "t_breakdown",
    "s_curve",
    "arc_sweep",
    "radial_spokes",
    "convergent_funnel",
    "spatial_zones",
})

VALID_INTERVENTION_STRENGTHS = frozenset({"none", "subtle", "strong"})

VALID_LANGUAGE_STRATEGIES = frozenset({
    "zh_holistic_multinuclear",
    "en_focal_open_rail",
    "auto",
})

VALID_HOP_ROLES = frozenset({
    "claim",
    "anchor",
    "premise",
    "mechanism",
    "proof",
    "outcome",
    "boundary",
})

VALID_HOP_CARRIERS = frozenset({
    "gaze_diagram",
    "prose",
    "diagram",
    "chart",
    "table",
    "custom_svg",
})

GAZE_INTERVENTION_BLOCKS = frozenset({
    "kappa_flow_track",
    "radial_focus_map",
    "convergent_funnel_arc",
    "spatial_zone_canvas",
})

MODE_TO_REQUIRED_ANCHORS: dict[str, set[str]] = {
    "radial_focus": {"center"},
    "convergent_arc": {"left_edge", "top_band"},
}

MODE_TO_ALLOWED_BACKBONES: dict[str, set[str]] = {
    "natural_gravity": {"z_scan", "t_breakdown"},
    "kappa_flow": {"s_curve", "arc_sweep"},
    "radial_focus": {"radial_spokes"},
    "convergent_arc": {"convergent_funnel"},
    "spatial_metaphor": {"spatial_zones"},
}


def recommended_language_strategy(language: str | None) -> str:
    """Derive reading-habit layout strategy from brief.language."""
    low = str(language or "").strip().lower()
    if low.startswith("en"):
        return "en_focal_open_rail"
    return "zh_holistic_multinuclear"


def _collect_page_block_ids(page: dict) -> set[str]:
    ids: set[str] = {"slide_header"}
    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            nid = node.get("id")
            if isinstance(nid, str) and nid.strip():
                ids.add(nid.strip())
            for k in ("blocks", "items", "children"):
                v = node.get(k)
                if isinstance(v, list):
                    for ch in v:
                        _walk(ch)
        elif isinstance(node, list):
            for ch in node:
                _walk(ch)
    _walk(page.get("blocks") or [])
    if isinstance(page.get("layout"), dict):
        _walk(page["layout"])
    return ids


def _collect_page_gaze_blocks(page: dict) -> list[str]:
    found: list[str] = []
    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            bk = str(node.get("block") or "").strip().removeprefix("ui.")
            if bk in GAZE_INTERVENTION_BLOCKS:
                found.append(bk)
            for k in ("blocks", "items", "children"):
                v = node.get(k)
                if isinstance(v, list):
                    for ch in v:
                        _walk(ch)
        elif isinstance(node, list):
            for ch in node:
                _walk(ch)
    _walk(page.get("blocks") or [])
    return found


def validate_page_gaze_ir(
    page: dict,
    *,
    language: str | None = None,
    known_block_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Deterministically validate optional `gaze_pattern` & `deductive_hops` on a slide."""
    pid = str(page.get("id") or "page")
    errors: list[str] = []
    warnings: list[str] = []

    block_ids = known_block_ids if known_block_ids is not None else _collect_page_block_ids(page)
    gaze_blocks = _collect_page_gaze_blocks(page)

    gp = page.get("gaze_pattern")
    normalized_gp: dict[str, str] | None = None
    if gp is not None:
        if not isinstance(gp, dict):
            errors.append(f"{pid}.gaze_pattern: must be a JSON object")
        else:
            mode = str(gp.get("mode") or "natural_gravity").strip()
            anchor = str(gp.get("entry_anchor") or ("center" if mode == "radial_focus" else "top_left")).strip()
            backbone = str(gp.get("flow_backbone") or "").strip()
            if not backbone:
                default_bb = {
                    "natural_gravity": "z_scan",
                    "kappa_flow": "s_curve",
                    "radial_focus": "radial_spokes",
                    "convergent_arc": "convergent_funnel",
                    "spatial_metaphor": "spatial_zones",
                }
                backbone = default_bb.get(mode, "z_scan")
            strength = str(gp.get("intervention_strength") or ("none" if mode == "natural_gravity" else "strong")).strip()
            lstrat = str(gp.get("language_strategy") or recommended_language_strategy(language)).strip()

            if mode not in VALID_GAZE_MODES:
                errors.append(f"{pid}.gaze_pattern.mode: unsupported {mode!r}; choose from {sorted(VALID_GAZE_MODES)}")
            if anchor not in VALID_ENTRY_ANCHORS:
                errors.append(f"{pid}.gaze_pattern.entry_anchor: unsupported {anchor!r}")
            if backbone not in VALID_FLOW_BACKBONES:
                errors.append(f"{pid}.gaze_pattern.flow_backbone: unsupported {backbone!r}")
            if strength not in VALID_INTERVENTION_STRENGTHS:
                errors.append(f"{pid}.gaze_pattern.intervention_strength: unsupported {strength!r}")
            if lstrat not in VALID_LANGUAGE_STRATEGIES:
                errors.append(f"{pid}.gaze_pattern.language_strategy: unsupported {lstrat!r}")

            req_anchors = MODE_TO_REQUIRED_ANCHORS.get(mode)
            if req_anchors and anchor not in req_anchors:
                errors.append(
                    f"{pid}.gaze_pattern: mode={mode!r} requires entry_anchor in {sorted(req_anchors)}, got {anchor!r}"
                )
            allow_bb = MODE_TO_ALLOWED_BACKBONES.get(mode)
            if allow_bb and backbone not in allow_bb:
                errors.append(
                    f"{pid}.gaze_pattern: mode={mode!r} requires flow_backbone in {sorted(allow_bb)}, got {backbone!r}"
                )
            if mode == "natural_gravity" and strength == "strong":
                warnings.append(f"{pid}.gaze_pattern: natural_gravity with strong intervention_strength is contradictory")
            normalized_gp = {
                "mode": mode,
                "entry_anchor": anchor,
                "flow_backbone": backbone,
                "intervention_strength": strength,
                "language_strategy": lstrat,
            }

    hops = page.get("deductive_hops")
    normalized_hops: list[dict[str, Any]] = []
    if hops is not None:
        if not isinstance(hops, list) or not 2 <= len(hops) <= 5:
            errors.append(f"{pid}.deductive_hops: expected a list of 2..5 sequential reasoning hops")
        else:
            seen_nums: list[int] = []
            has_backward_link = False
            for idx, h in enumerate(hops):
                where = f"{pid}.deductive_hops[{idx}]"
                if not isinstance(h, dict):
                    errors.append(f"{where}: must be an object")
                    continue
                hnum = h.get("hop")
                expected_num = idx + 1
                if type(hnum) is not int or hnum != expected_num:
                    errors.append(f"{where}.hop: must be contiguous integer {expected_num} (got {hnum!r})")
                else:
                    seen_nums.append(hnum)
                role = str(h.get("role") or "").strip()
                if role not in VALID_HOP_ROLES:
                    errors.append(f"{where}.role: unsupported {role!r}; choose from {sorted(VALID_HOP_ROLES)}")
                bid = str(h.get("block_id") or "").strip()
                if not bid:
                    errors.append(f"{where}.block_id: required nonempty block_id")
                elif block_ids and bid not in block_ids:
                    errors.append(f"{where}.block_id: unknown block_id {bid!r} on page {pid!r}")
                label = str(h.get("label") or "").strip()
                if not label:
                    errors.append(f"{where}.label: required concise description of what reader absorbs at Hop {expected_num}")
                ans = h.get("answers_hop")
                if ans is not None:
                    if type(ans) is not int or not (1 <= ans < expected_num):
                        errors.append(f"{where}.answers_hop: must reference an earlier hop 1..{expected_num - 1} (got {ans!r})")
                    else:
                        has_backward_link = True
                carrier = str(h.get("carrier") or "").strip()
                if carrier and carrier not in VALID_HOP_CARRIERS:
                    errors.append(f"{where}.carrier: unsupported {carrier!r}; choose from {sorted(VALID_HOP_CARRIERS)}")
                normalized_hops.append({
                    "hop": expected_num,
                    "role": role,
                    "block_id": bid,
                    "label": label,
                    "raises_question": str(h.get("raises_question") or "").strip() or None,
                    "answers_hop": ans,
                    "carrier": carrier or None,
                })
            if len(hops) >= 2 and not has_backward_link and not errors:
                warnings.append(
                    f"{pid}.deductive_hops: no hop specifies answers_hop linking back to an earlier hop; "
                    "verify that later visual blocks actually prove or unpack earlier claims"
                )

    if gaze_blocks and normalized_gp is None:
        warnings.append(
            f"{pid}: uses gaze-intervention block(s) {gaze_blocks} without explicit gaze_pattern declaration"
        )

    return {
        "page_id": pid,
        "valid": len(errors) == 0,
        "has_gaze_pattern": normalized_gp is not None,
        "has_deductive_hops": len(normalized_hops) > 0,
        "gaze_blocks": gaze_blocks,
        "gaze_pattern": normalized_gp,
        "deductive_hops": normalized_hops,
        "errors": errors,
        "warnings": warnings,
    }


def extract_deck_gaze_ir(document: dict) -> dict[str, Any]:
    """Validate and summarize Cognitive-Gaze IR across all pages of an author document."""
    brief = document.get("brief") if isinstance(document.get("brief"), dict) else {}
    lang = brief.get("language")
    pages_out: list[dict[str, Any]] = []
    all_errors: list[str] = []
    all_warnings: list[str] = []
    for page in document.get("pages") or []:
        if not isinstance(page, dict):
            continue
        res = validate_page_gaze_ir(page, language=lang)
        pages_out.append(res)
        all_errors.extend(res["errors"])
        all_warnings.extend(res["warnings"])
    return {
        "version": GAZE_IR_VERSION,
        "language_strategy": recommended_language_strategy(lang),
        "valid": len(all_errors) == 0,
        "errors": all_errors,
        "warnings": all_warnings,
        "gaze_ir_page_count": sum(1 for p in pages_out if p["has_gaze_pattern"] or p["has_deductive_hops"]),
        "gaze_block_pages": [p["page_id"] for p in pages_out if p["gaze_blocks"]],
        "pages": pages_out,
    }
